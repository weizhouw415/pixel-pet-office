"""Map Codex account windows to the board's five-hour and weekly slots."""
import json


FIVE_HOURS = 5 * 60
WEEK = 7 * 24 * 60


def read_limits(server):
    data = server.request(2, 'account/rateLimits/read', {})
    default = data.get('rateLimits') or {}
    rate = (data.get('rateLimitsByLimitId') or {}).get('codex') or default
    plan = rate.get('planType') or default.get('planType')
    if not plan or plan == 'unknown':
        # Some versions only report the subscription on the account itself.
        try:
            account = server.request(3, 'account/read', {'refreshToken': False}).get('account')
            plan = (account or {}).get('planType')
        except (OSError, RuntimeError):
            pass
    plan = str(plan).lower()
    if plan in ('pro', 'prolite'):
        plan = 'pro'
    elif plan != 'plus':
        plan = 'unknown'

    primary, secondary = rate.get('primary'), rate.get('secondary')
    # Older servers can omit durations. Only fall back to position for
    # unlabelled windows, never mistake an explicit five-hour window for a week.
    fallback = WEEK if plan == 'pro' and not secondary else FIVE_HOURS
    windows = {}
    for item, legacy_duration in ((primary, fallback), (secondary, WEEK)):
        if not item or type(item.get('usedPercent')) is not int:
            continue
        duration = item.get('windowDurationMins')
        if duration is None:
            windows.setdefault(legacy_duration, item)
        else:
            windows[duration] = item

    def window(duration):
        item = windows.get(duration)
        if not item:
            return None
        return {'remaining_percent': max(0, min(100, 100 - item['usedPercent'])),
                'resets_at': item.get('resetsAt')}

    return {'plan': plan, 'five_hour': None if plan == 'pro' else window(FIVE_HOURS),
            'weekly': window(WEEK), 'credits': rate.get('credits'),
            'reset_cards': data.get('rateLimitResetCredits')}


if __name__ == '__main__':
    # Use the same installed PixelPetStation app-server client as voice_pipeline.
    from codex_usage import Server
    server = Server()
    try:
        print(json.dumps(read_limits(server)))
    finally:
        server.close()
