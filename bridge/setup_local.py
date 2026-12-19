#!/usr/bin/env python3
"""Optional standalone loopback relay. Prefer the Trade Desk pairing UI."""
import json
import sys
from managed import STATE, ManagedRelay


def main():
    relay=ManagedRelay()
    try:
        p=STATE/'private-config.json'
        symbol=json.loads(p.read_text(encoding='utf-8'))['symbol'] if p.exists() else input('Exact broker symbol: ').strip()
        url=relay.start(symbol)
        print('Personal loopback relay:',url,'|',symbol)
        if input('Type SHOW to display scoped credentials in this local console: ').strip()=='SHOW':
            print('LEGENDS_RESEARCH_TOKEN (read-only AI):',relay.config['research_token'])
            print('LEGENDS_AI_TOKEN (optional draft operator):',relay.config['ai_token'])
            print('DESK_TOKEN (local Desk only):',relay.config['desk_token'])
        print('Keep this window open. Do not share credentials in chat. Press Enter to stop.')
        input()
        return 0
    except KeyboardInterrupt: return 0
    except Exception:
        print('Setup failed; check port, exact symbol and private config. No broker order sent.',file=sys.stderr); return 1
    finally: relay.stop()
if __name__=='__main__': sys.exit(main())
