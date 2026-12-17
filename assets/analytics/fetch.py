"""Fetch public aggregates with GitHub CLI. Never persist raw API responses."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import json
import subprocess

LOGIN = 'Gebre-Git'
DAY = timedelta(days=1)


def query(fields, **variables):
    args = ['gh', 'api', 'graphql', '-f', 'query=' + fields]
    for key, value in variables.items():
        args += ['-f', f'{key}={value}']
    response = json.loads(subprocess.check_output(args, timeout=90))
    if response.get('errors'):
        raise ValueError('Incomplete GitHub response')
    return response['data']


def streaks(days):
    current = longest = None
    # Today's empty cell does not break a run through yesterday.
    max_day = max(days)
    for day, count in days.items():
        if count:
            start = current['from'] if current else day.isoformat()
            current = {'days': (current['days'] if current else 0) + 1,
                       'from': start, 'to': day.isoformat()}
            if not longest or current['days'] > longest['days']:
                longest = current
        elif day != max_day:
            current = None
    return {'current': current, 'longest': longest}


def calendar(joined, today):
    days = {}
    for year in range(joined.year, today.year + 1):
        start = max(joined, date(year, 1, 1))
        end = min(today, date(year, 12, 31))
        result = query('''query($login:String!, $start:DateTime!, $end:DateTime!) {
          user(login:$login) { contributionsCollection(from:$start, to:$end) {
            contributionCalendar { totalContributions weeks {
              contributionDays { date contributionCount }
            } }
          } }
        }''', login=LOGIN, start=f'{start}T00:00:00Z', end=f'{end}T23:59:59Z')
        cal = result['user']['contributionsCollection']['contributionCalendar']
        chunk = {date.fromisoformat(d['date']): d['contributionCount']
                 for week in cal['weeks'] for d in week['contributionDays']
                 if str(start) <= d['date'] <= str(end)}
        if len(chunk) != (end-start).days+1 or sum(chunk.values()) != cal['totalContributions']:
            raise ValueError(f'Incomplete calendar for {year}')
        days.update(chunk)
    return dict(sorted(days.items()))


def timing(repos, author, start, today):
    since, until = f'{start}T00:00:00Z', f'{today}T23:59:59Z'
    bins, seen, timestamps, counts = [0]*24, set(), [], []
    for repo in sorted(repos):
        variables = dict(id=repos[repo], author=author, since=since, until=until)
        before = len(seen)
        while True:
            result = query("""query($id:ID!, $author:ID!, $since:GitTimestamp!,
                                  $until:GitTimestamp!, $cursor:String) {
              node(id:$id) { ... on Repository { defaultBranchRef { target {
                ... on Commit { history(first:100, after:$cursor, author:{id:$author},
                                         since:$since, until:$until) {
                  nodes { oid authoredDate }
                  pageInfo { endCursor hasNextPage }
                } }
              } } } }
            }""", **variables)
            branch = result['node']['defaultBranchRef']
            if not branch:
                break
            history = branch['target']['history']
            for commit in history['nodes']:
                stamp = commit['authoredDate']
                if since <= stamp <= until and commit['oid'] not in seen:
                    seen.add(commit['oid'])
                    timestamps.append(stamp)
                    bins[(datetime.fromisoformat(stamp).hour+3) % 24] += 1
            if not history['pageInfo']['hasNextPage']:
                break
            variables['cursor'] = history['pageInfo']['endCursor']
        counts.append({'repository': repo, 'commits': len(seen)-before})
    return {'from': since, 'to': until,
            'scope': 'Public default branches, deduplicated by SHA',
            'repositories': counts, 'sample_size': len(seen),
            'timezone': 'EAT (UTC+03:00)', 'bins': bins,
            'earliest_authored_at': min(timestamps, default=None),
            'latest_authored_at': max(timestamps, default=None)}


def repositories():
    repos = {}
    stars, languages = 0, Counter()
    variables = {'login': LOGIN}
    while True:
        page = query('''query($login:String!, $cursor:String) {
          user(login:$login) {
            repositories(first:50, after:$cursor, privacy:PUBLIC, ownerAffiliations:OWNER) {
              pageInfo { hasNextPage endCursor }
              nodes { id nameWithOwner isFork stargazerCount languages(first:100) {
                totalSize edges { size node { name } }
              } }
            }
          }
        }''', **variables)['user']['repositories']
        for repo in page['nodes']:
            repos[repo['nameWithOwner']] = repo['id']
            stars += repo['stargazerCount']
            if repo['isFork']:
                continue
            # GitHub Linguist applies generated/vendor and .gitattributes filters.
            langs = repo['languages']
            if sum(edge['size'] for edge in langs['edges']) != langs['totalSize']:
                raise ValueError('Incomplete language data')
            for edge in langs['edges']:
                languages[edge['node']['name']] += edge['size']
        if not page['pageInfo']['hasNextPage']:
            return repos, stars, dict(sorted(languages.items(), key=lambda item: (-item[1], item[0])))
        variables['cursor'] = page['pageInfo']['endCursor']


def fetch():
    today = datetime.now(timezone.utc).date()
    # Start just after the previous anniversary, clamping leap day.
    try:
        start = today.replace(year=today.year-1) + DAY
    except ValueError:
        start = date(today.year-1, 3, 1)
    data = query('''query($login:String!, $start:DateTime!, $end:DateTime!,
                          $prs:String!, $issues:String!) {
      prs: search(query:$prs, type:ISSUE) { issueCount }
      issues: search(query:$issues, type:ISSUE) { issueCount }
      user(login:$login) {
        id createdAt
        repositoriesContributedTo(privacy:PUBLIC, includeUserRepositories:true) { totalCount }
        contributionsCollection(from:$start, to:$end) {
          totalCommitContributions totalPullRequestContributions
          totalIssueContributions totalPullRequestReviewContributions
          contributionCalendar { totalContributions }
        }
      }
    }''', login=LOGIN, start=f'{start}T00:00:00Z', end=f'{today}T23:59:59Z',
                 prs=f'author:{LOGIN} is:public is:pr', issues=f'author:{LOGIN} is:public is:issue')
    user = data['user']
    joined = date.fromisoformat(user['createdAt'][:10])
    days = calendar(joined, today)
    window = {d: n for d, n in days.items() if d >= start}
    activity = user['contributionsCollection']
    if sum(window.values()) != activity['contributionCalendar']['totalContributions']:
        raise ValueError('Calendar changed during refresh')
    monthly = Counter()
    for day, count in window.items():
        monthly[day.strftime('%Y-%m')] += count
    repos, stars, languages = repositories()
    return {
        'as_of': str(today), 'from': str(start), 'to': str(today),
        'source': f'https://github.com/users/{LOGIN}/contributions',
        'total': sum(window.values()), 'active_days': sum(n > 0 for n in window.values()),
        'last_30_days': sum(n for d, n in window.items() if d > today-30*DAY),
        'monthly': monthly,
        'mix': {'Commits': activity['totalCommitContributions'],
                'Pull requests': activity['totalPullRequestContributions'],
                'Issues': activity['totalIssueContributions'],
                'PR reviews': activity['totalPullRequestReviewContributions']},
        'timing': timing(repos, user['id'], start, today),
        'stars': stars, 'prs': data['prs']['issueCount'], 'issues': data['issues']['issueCount'],
        'repositories_contributed_to': user['repositoriesContributedTo']['totalCount'],
        'language_bytes': languages, 'joined': str(joined),
        'lifetime': sum(days.values()), 'streaks': streaks(days),
    }
