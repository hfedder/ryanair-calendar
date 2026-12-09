#!/usr/bin/env python3
"""Conservative, dependency-free security gate for generated calendar files.

Usage: python validate_ics_security.py path/to/calendar.ics
Fails closed with exit status 1. Test against both existing generators before wiring
into a publishing workflow. This is a content policy, not a malware scanner.
"""
import argparse
import re
import sys
from pathlib import Path

MAX_BYTES = 4_000_000
MAX_EVENTS = 10_000
MAX_LINE = 8192
MAX_VALUE = 4096
ALLOWED_PROPERTIES = {
    'BEGIN', 'END', 'VERSION', 'PRODID', 'CALSCALE', 'METHOD',
    'X-WR-CALNAME', 'X-WR-TIMEZONE', 'X-WR-CALDESC',
    'UID', 'DTSTAMP', 'DTSTART', 'DTEND', 'SUMMARY', 'DESCRIPTION',
    'LOCATION', 'STATUS', 'TRANSP', 'SEQUENCE', 'CREATED',
    'LAST-MODIFIED', 'CATEGORIES', 'GEO', 'PRIORITY',
}
BLOCKED_PROPERTIES = {
    'ATTACH', 'URL', 'ORGANIZER', 'ATTENDEE', 'TRIGGER', 'ACTION',
    'REQUEST-STATUS', 'CONFERENCE', 'IMAGE', 'SOURCE', 'REFRESH-INTERVAL',
}
ALLOWED_COMPONENTS = {'VCALENDAR', 'VEVENT'}
DATE_RE = re.compile(r'^\d{8}(?:T\d{6}Z?)?$')
PROPERTY_RE = re.compile(r'^([A-Za-z0-9-]+)((?:;[^:]*)?):(.*)$', re.S)
LINK_RE = re.compile(r'(?i)(?:https?://|www\.|javascript:|data:|file:|\\\\)')


def validate(path: Path):
    data = path.read_bytes()
    if not data or len(data) > MAX_BYTES:
        raise ValueError('ICS file empty or exceeds 4 MB')
    if b'\x00' in data:
        raise ValueError('NUL byte detected')
    text = data.decode('utf-8-sig', errors='strict')
    if '\r' in text.replace('\r\n', ''):
        raise ValueError('Unexpected CR characters')
    physical = text.splitlines()
    logical = []
    for line in physical:
        if len(line) > MAX_LINE:
            raise ValueError('Physical line too long')
        if line.startswith((' ', '\t')):
            if not logical:
                raise ValueError('Orphan folded line')
            logical[-1] += line[1:]
        else:
            logical.append(line)
    if not logical or logical[0] != 'BEGIN:VCALENDAR' or logical[-1] != 'END:VCALENDAR':
        raise ValueError('Invalid VCALENDAR envelope')
    stack = []
    events = 0
    event_fields = set()
    uids = set()
    for lineno, line in enumerate(logical, 1):
        if not line or any(ord(c) < 32 and c != '\t' for c in line):
            raise ValueError(f'Invalid control character or empty line at {lineno}')
        m = PROPERTY_RE.fullmatch(line)
        if not m:
            raise ValueError(f'Malformed property at logical line {lineno}')
        prop, params, value = m.groups()
        prop = prop.upper()
        if prop in BLOCKED_PROPERTIES or prop not in ALLOWED_PROPERTIES:
            raise ValueError(f'Unapproved property {prop} at line {lineno}')
        if len(value) > MAX_VALUE:
            raise ValueError(f'Property value too long at line {lineno}')
        if LINK_RE.search(value) or LINK_RE.search(params):
            raise ValueError(f'Link or URI-like content at line {lineno}')
        if prop in ('BEGIN', 'END'):
            if params:
                raise ValueError('Component marker cannot have parameters')
            if value not in ALLOWED_COMPONENTS:
                raise ValueError(f'Unapproved component {value}')
            if prop == 'BEGIN':
                if value == 'VCALENDAR' and stack:
                    raise ValueError('Nested calendar')
                if value == 'VEVENT' and stack != ['VCALENDAR']:
                    raise ValueError('Unexpected VEVENT nesting')
                stack.append(value)
                if value == 'VEVENT':
                    events += 1
                    if events > MAX_EVENTS:
                        raise ValueError('Too many events')
                    event_fields = set()
            else:
                if not stack or stack[-1] != value:
                    raise ValueError('Mismatched END')
                if value == 'VEVENT' and not {'UID', 'DTSTART', 'SUMMARY'} <= event_fields:
                    raise ValueError('Event missing UID, DTSTART or SUMMARY')
                stack.pop()
            continue
        if not stack:
            raise ValueError('Property outside calendar')
        if params and (len(params) > 256 or any(c in params for c in '\r\n')):
            raise ValueError('Invalid property parameters')
        if prop in {'DTSTART', 'DTEND', 'DTSTAMP', 'CREATED', 'LAST-MODIFIED'}:
            if not DATE_RE.fullmatch(value):
                raise ValueError(f'Invalid date/time syntax for {prop}')
        if stack[-1] == 'VEVENT':
            event_fields.add(prop)
            if prop == 'UID':
                if value in uids:
                    raise ValueError('Duplicate event UID')
                uids.add(value)
    if stack:
        raise ValueError('Unclosed calendar component')
    if events == 0:
        raise ValueError('No events')
    print(f'Security validation passed: {path.name}, {events} events, {len(data)} bytes')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('files', nargs='+', type=Path)
    args = parser.parse_args()
    try:
        for path in args.files:
            validate(path)
    except (OSError, UnicodeError, ValueError) as exc:
        print(f'SECURITY VALIDATION FAILED: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
