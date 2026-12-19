#!/usr/bin/env python3
"""Regenerate aggregate activity SVGs for mazy06. Requires Python 3.9+ and gh.

Use GitHub CLI locally or a dedicated read-only GitHub Actions secret. This script never pushes a
commit, changes repository visibility or requests repository names, files,
commit messages, issues or account credentials. All queries are read-only.
"""
import argparse
import json
import re
import subprocess
from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets' / 'activity'
OWNER = 'mazy06'
MONTHS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.',
          'août', 'sept.', 'oct.', 'nov.', 'déc.']
ONE = timedelta(days=1)


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def api(*args):
    response = subprocess.run(['gh', 'api', *args], check=True, stdout=subprocess.PIPE)
    return json.loads(response.stdout)


def query(fields):
    result = api('graphql', '-f', 'query=query {viewer {login ' + fields + '}}')
    require(not result.get('errors'), 'Réponse GraphQL incomplète.')
    viewer = result['data']['viewer']
    require(viewer['login'] == OWNER, 'Compte inattendu.')
    return viewer


def period(first, last):
    return f'contributionsCollection(from:"{first}T00:00:00Z",to:"{last}T23:59:59Z")'


def collect():
    # Use completed UTC days so a profile commit cannot change its own report.
    last = datetime.now(timezone.utc).date() - ONE
    first = last - 364 * ONE
    account = api('user', '--jq', '{login, owned_private_repos, public_repos}')
    require(account['login'] == OWNER, 'Utiliser la session GitHub de mazy06.')
    # A fine-grained token may not return the private repository count in REST.
    require(api('repos/mazy06/mazy06', '--jq', '{private}').get('private'),
            'Le profil doit être privé pour actualiser ces statistiques.')

    # Repository totals include forks. Language counts exclude them.
    repos = Counter()
    languages = Counter()
    cursor = ''
    while True:
        page = query('repositories(ownerAffiliations:OWNER,first:100' + cursor + '''){
          nodes {isFork isPrivate primaryLanguage {name}}
          pageInfo {hasNextPage endCursor}
        }''')['repositories']
        for repo in page['nodes']:
            repos['private' if repo['isPrivate'] else 'public'] += 1
            if not repo['isFork'] and repo['primaryLanguage']:
                languages[repo['primaryLanguage']['name']] += 1
        if not page['pageInfo']['hasNextPage']:
            break
        cursor = ',after:' + json.dumps(page['pageInfo']['endCursor'])
    require(repos['public'] == account['public_repos'] and
            repos['private'] > 0 and
            (account.get('owned_private_repos') is None or repos['private'] == account['owned_private_repos']),
            'La liste des dépôts est incomplète.')

    year = query('activity:' + period(first, last) + '''{
      totalCommitContributions totalPullRequestContributions totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {totalContributions weeks {contributionDays {date contributionCount}}}
    }''')['activity']
    require(year['restrictedContributionsCount'] == 0,
            'Certaines contributions sont masquées. Vérifier les droits.')
    calendar = year['contributionCalendar']
    days = {day['date']: day['contributionCount'] for week in calendar['weeks']
            for day in week['contributionDays']}
    expected = [first + i * ONE for i in range(365)]
    require(set(days) == {str(d) for d in expected} and
            sum(days.values()) == calendar['totalContributions'],
            'Calendrier incomplet.')

    # The per-repository connection groups commits by day. Chunks of 73
    # days stay below GitHub's 100-node page limit even with daily commits.
    blocks = []
    for i in range(5):
        start = first + i * 73 * ONE
        blocks.append(f'b{i}:' + period(start, start + 72 * ONE) + '''{
          totalCommitContributions
          commitContributionsByRepository(maxRepositories:100) {
            repository {isPrivate}
            contributions(first:100) {pageInfo {hasNextPage} nodes {commitCount}}
          }
        }''')
    commits = Counter()
    result = query(' '.join(blocks))
    for i in range(5):
        block = result[f'b{i}']
        part = Counter()
        for row in block['commitContributionsByRepository']:
            group = row['contributions']
            require(not group['pageInfo']['hasNextPage'], 'Commits paginés.')
            scope = 'private' if row['repository']['isPrivate'] else 'public'
            part[scope] += sum(node['commitCount'] for node in group['nodes'])
        require(sum(part.values()) == block['totalCommitContributions'],
                'Répartition incomplète pour une période.')
        commits.update(part)
    require(sum(commits.values()) == year['totalCommitContributions'],
            'Écart entre le cumul et le total annuel.')
    return dict(first=first, last=last, repos=repos, languages=languages,
                days=[(d, days[str(d)]) for d in expected], commits=commits,
                total=calendar['totalContributions'], issues=year['totalIssueContributions'],
                pulls=year['totalPullRequestContributions'])


def number(n):
    return format(n, ',').replace(',', ' ')


def date_fr(d):
    return f'{d.day} {MONTHS[d.month-1]} {d.year}'


def summary(data):
    c, r = data['commits'], data['repos']
    return (f"Du {date_fr(data['first'])} au {date_fr(data['last'])}, "
            f"{number(data['total'])} contributions, {number(sum(c.values()))} commits "
            f"({number(c['public'])} publics et {number(c['private'])} privés), "
            f"{number(data['pulls'])} pull requests et {data['issues']} issues. "
            f"{r['public']} dépôts publics et {r['private']} privés.")


INK = '#f2f5ff'
MUTED = '#acbbd8'
MINT = '#51ead9'
PINK = '#f07cc6'
LILAC = '#b7a0ff'
BLUE = '#76bcff'
LEVEL = ['#1e2b47', '#374583', '#526be0', '#28b9c9', '#68f3de']


def text(x, y, value, size=17, color=INK, weight=500, anchor='start', mono=False):
    font = 'ui-monospace,Menlo,Consolas,monospace' if mono else 'Arial,Helvetica,sans-serif'
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{font}" '
            f'font-size="{size}" fill="{color}" font-weight="{weight}">{escape(str(value))}</text>')


def box(x, y, w, h, color, radius=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{color}"/>'


def cat(x, y, span, animate):
    # A hand-drawn pixel cat walks above the grid, never covering the data.
    sprite = [
        '...........w...w..',
        '..........www.www.',
        '..........wwwwwww.',
        '.w........w.w.w.w.',
        '.ww.......wwwwwww.',
        '..www....ppppppp..',
        '....wwwwwwwwwww...',
        '.....wwwwwwwwww...',
        '.....wwwwwwwww....',
    ]
    blocks = ''.join(box(i*2, j*2, 2, 2, PINK if v == 'p' else INK)
                     for j, line in enumerate(sprite) for i, v in enumerate(line) if v != '.')
    feet = '<path fill="#f2f5ff" d="M10 18h4v4h-4zM23 18h4v4h-4z"/>'
    if not animate:
        return f'<g transform="translate({x+span-30} {y-5}) scale(1.22)">{blocks}{feet}</g>'
    return f'''<style>
      @keyframes cross{{from{{transform:translateX(0)}}to{{transform:translateX({round((span+75)/1.22)}px)}}}}
      @keyframes step{{50%{{transform:translateX(3px)}}}}
      @keyframes jump{{0%,82%,100%{{transform:translateY(0)}}91%{{transform:translateY(-9px)}}}}
      @media (prefers-reduced-motion:no-preference){{
        .walk{{animation:cross 18s linear -7s infinite}}
        .feet{{animation:step .48s steps(2) infinite}}
        .jump{{animation:jump 3.6s ease-in-out infinite}}
      }}
    </style>
    <clipPath id="strip">{box(x-18,y-19,span+36,49,INK)}</clipPath>
    <g clip-path="url(#strip)"><g transform="translate({x-48} {y-5}) scale(1.22)">
    <g class="walk"><g class="jump">{blocks}<g class="feet">{feet}</g></g></g></g></g>'''


def draw(data, mobile=False, animate=True):
    width, height = (600, 821) if mobile else (1000, 584)
    margin = 30 if mobile else 36
    r, c = data['repos'], data['commits']
    days = data['days']
    active = sum(value > 0 for _, value in days)
    period_text = f"{date_fr(data['first'])} – {date_fr(data['last'])}"
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title description">',
           '<title id="title">Activité GitHub de mazy06</title>',
           '<desc id="description">' + summary(data) + '</desc>',
           box(0, 0, width, height, '#0c1327', 22),
           '<path d="M36 42h7l5-12 8 24 6-14h8" stroke="#51ead9" stroke-width="3.5" '
           'fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
           text(85, 51, 'Activité GitHub', 29 if mobile else 26, INK, 700),
           text(margin if mobile else width-margin, 88 if mobile else 48,
                period_text, 21 if mobile else 17, MUTED, 500, 'start' if mobile else 'end')]
    stats = [
        (data['total'], 'Contributions', f'{active} jours actifs', MINT),
        (sum(c.values()), 'Commits', f"{number(c['public'])} publics · {number(c['private'])} privés", LILAC),
        (data['pulls'], 'Pull requests', f"{data['issues']} issues ouvertes", PINK),
        (sum(r.values()), 'Dépôts', f"{r['public']} publics · {r['private']} privés", BLUE),
    ]
    for i, (n, desc, sub, color) in enumerate(stats):
        x = [margin, 310][i%2] if mobile else [margin, 263, 546, 797][i]
        y = 142 + i//2 * 133 if mobile else 116
        out.extend([text(x, y, number(n), 45 if mobile else 40, color, 700),
                    text(x, y + 31, desc, 23 if mobile else 20, INK, 600),
                    text(x, y + 58, sub, 20 if mobile else 16, MUTED)])

    # Weeks begin on Sunday, like the GitHub contribution graph.
    origin = days[0][0] - ((days[0][0].weekday()+1) % 7)*ONE
    columns = (days[-1][0] - origin).days // 7 + 1
    step = (width-2*margin) / columns
    top = 418 if mobile else 234
    out.append(box(margin, top-7, width-2*margin, 1, '#2b3b58'))
    out.append(cat(margin, top-29, width-2*margin+24, animate))
    colors = {tone: [] for tone in LEVEL}
    for day, n in days:
        i, j = divmod((day-origin).days, 7)
        x, y = round(margin+i*step, 1), round(top+j*step, 1)
        side = round(step*(.80 if mobile else .81), 1)
        tone = LEVEL[sum(n >= cut for cut in (1, 5, 15, 40))]
        colors[tone].append(f'M{x} {y}h{side}v{side}h-{side}Z')
        if day.day == 1 and i < columns-2 and (not mobile or day.month%2):
            out.append(text(x, round(top+7*step+21), MONTHS[day.month-1],
                            18 if mobile else 15, MUTED))
    for fill, pixels in colors.items():
        out.append(f'<path fill="{fill}" d="{"".join(pixels)}"/>')
    bar_y = 571 if mobile else 444
    lang = data['languages']
    total = sum(lang.values())
    top_langs = sorted(lang.items(), key=lambda x: (-x[1], x[0]))[:4]
    others = total - sum(val for _,val in top_langs)
    if others:
        top_langs.append(('Autres', others))
    palette = [MINT, '#9285fc', '#ffc674', '#f07cc6', '#6682a5']
    out.append(text(margin, bar_y-17, f'Langage principal · {total} dépôts hors forks', 22 if mobile else 18, INK, 600))
    used = 0
    for i, (language, count) in enumerate(top_langs):
        start = round((width - 2*margin)*used/total)
        used += count
        finish = round((width - 2*margin)*used/total)
        out.append(box(margin+start, bar_y, max(1, finish-start-3), 11, palette[i], 3))
        x = [margin, 205, 413][i%3] if mobile else [margin,200,415,630,823][i]
        y = bar_y + (51 + (i//3)*39 if mobile else 37)
        x = [margin, 211][i-3] if mobile and i>=3 else x
        out.append(box(x,y-12,12,12,palette[i],3))
        out.append(text(x+21,y,language+' '+str(count), 21 if mobile else 17, MUTED, 500))
    out.append('<!-- public:start --><!-- public:end -->')
    out.append('</svg>')
    return '\n'.join(out) + '\n'


PUBLIC_START = '<!-- public:start -->'
PUBLIC_END = '<!-- public:end -->'


def recent_public():
    """Only public search totals are needed. Never persist search results."""
    last = datetime.now(timezone.utc).date() - ONE
    first = last - 29 * ONE

    def count(resource, filters):
        params = urlencode(dict(q=f'author:{OWNER} is:public {filters}{first}..{last}', per_page=1))
        value = api(f'search/{resource}?{params}', '--jq', '{total_count, incomplete_results}')
        require(value.get('incomplete_results') is False, 'Recherche publique incomplète.')
        return int(value['total_count'])

    return (first, last, count('commits', 'author-date:'), count('issues', 'is:pr created:'))


def monthly_strip(data, mobile):
    first, last, commits, pulls = data
    x, y = (30, 699) if mobile else (36, 499)
    w = 540 if mobile else 928
    dates = f'{first:%d/%m} – {last:%d/%m/%Y}'
    content = [box(x, y, w, 1, '#2b3b58'),
               text(x, y + 38 if mobile else y + 32, 'Activité publique · 30 jours',
                    22 if mobile else 18, INK, 600),
               text(x if not mobile else x+w, y + (38 if mobile else 58), dates,
                    19 if mobile else 16, MUTED, 500, 'end' if mobile else 'start')]
    for j, (n, desc, col) in enumerate([(commits, 'commits', MINT), (pulls, 'pull requests', LILAC)]):
        pos = x + ([0, 254][j] if mobile else [433, 679][j])
        baseline = y + (88 if mobile else 50)
        content.append(text(pos, baseline, number(n), 31 if mobile else 28, col, 700))
        advance = max(50, len(number(n)) * (19 if mobile else 17) + 10)
        content.append(text(pos+advance, baseline, desc, 22 if mobile else 19, MUTED))
    return ''.join(content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--public-only', action='store_true',
                        help='Update public counters and retain the dated private summary.')
    options = parser.parse_args()
    require(api('repos/mazy06/mazy06', '--jq', '{private}').get('private'),
            'Le dépôt de profil doit être privé.')
    public = recent_public()
    data = None if options.public_only else collect()
    require(ASSETS.is_dir(), 'Répertoire de graphiques introuvable.')
    source_file = ROOT / 'README.md'
    source = source_file.read_text(encoding='utf-8')
    marker = 'src="./assets/activity/github.svg" alt="'
    require(source.count(marker) == 1, 'Balise de statistiques manquante ou dupliquée.')
    before, tail = source.split(marker)
    old_alt, after = tail.split('"', 1)
    base = summary(data) if data else old_alt.split(' Activité publique sur 30 jours')[0]
    suffix = (f' Activité publique sur 30 jours au {date_fr(public[1])} : '
              f'{number(public[2])} commits et {number(public[3])} pull requests.')
    changes = {source_file: before + marker + base + suffix + '"' + after}
    for mobile in (False, True):
        for animate in (True, False):
            name = 'github' + ('-mobile' if mobile else '') + ('' if animate else '-fixe') + '.svg'
            path = ASSETS / name
            chart = draw(data, mobile, animate) if data else path.read_text(encoding='utf-8')
            require(chart.count(PUBLIC_START) == chart.count(PUBLIC_END) == 1,
                    'Zone publique absente ou dupliquée.')
            left = chart.split(PUBLIC_START)[0]
            right = chart.split(PUBLIC_END)[1]
            left = re.sub(r'<desc id="description">.*?</desc>',
                          '<desc id="description">' + escape(base + suffix) + '</desc>', left)
            changes[path] = left + PUBLIC_START + monthly_strip(public, mobile) + PUBLIC_END + right
    for target, content in changes.items():
        target.write_text(content, encoding='utf-8')
    print('Activité publique actualisée.' if data is None else 'Activités publique et privée actualisées.')


if __name__ == '__main__':
    main()
