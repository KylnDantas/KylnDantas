import json
import os
from collections import Counter
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen

query = """
query($after:String){
  user(login:"KylnDantas"){
    contributionsCollection {
      totalCommitContributions totalIssueContributions totalPullRequestContributions
      contributionCalendar {totalContributions weeks{contributionDays{date contributionCount}}}
    }
    repositories(first:50,after:$after,privacy:PUBLIC,isFork:false,ownerAffiliations:OWNER){
      pageInfo{hasNextPage endCursor}
      nodes{stargazerCount languages(first:30,orderBy:{field:SIZE,direction:DESC}){
        edges{size node{name color}}
      }}
    }
  }
}
"""
languages = Counter()
colors = {}
stars = 0
cursor = None
while True:
    body = json.dumps(dict(query=query, variables=dict(after=cursor))).encode()
    request = Request("https://api.github.com/graphql", body,
                      {"Authorization": "Bearer " + os.environ["GH_TOKEN"], "Content-Type":"application/json"})
    with urlopen(request, timeout=60) as response:
        result = json.load(response)
    if result.get("errors"):
        raise RuntimeError(result["errors"])
    user = result["data"]["user"]
    repos = user["repositories"]
    for repo in repos["nodes"]:
        stars += repo["stargazerCount"]
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            if name != "HTML":
                languages[name] += edge["size"]
                colors[name] = edge["node"]["color"] or "#ccc"
    if not repos["pageInfo"]["hasNextPage"]:
        break
    cursor = repos["pageInfo"]["endCursor"]

c = user["contributionsCollection"]
calendar = c["contributionCalendar"]
days = [d for w in calendar["weeks"] for d in w["contributionDays"]]
current = longest = 0
for day in days:
    if day["contributionCount"]:
        current += 1
        longest = max(current, longest)
    elif day != days[-1]:
        current = 0

svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 294" font-family="Verdana, sans-serif">',
       '<rect width="800" height="294" rx="14" fill="#011627"/>',
       '<path d="M28 119H772M367 139V271M270 23V79M530 23V79" stroke="#24435c"/>']

def label(x, y, value, size=15, color="#d6deeb", anchor="start", weight=400):
    svg.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" font-weight="{weight}" fill="{color}">{escape(str(value))}</text>')

for x, number, title in [(140, calendar["totalContributions"], "Contributions"),
                         (400, current, "Current streak · days"), (660, longest, "Longest streak · days")]:
    label(x, 47, f"{number:,}", 30, "#82aaff" if x != 400 else "#ffcb8b", "middle", 700)
    label(x, 75, title, 15, anchor="middle")
label(400, 103, days[0]["date"] + "   —   " + days[-1]["date"], 12, "#91abc2", "middle")
for i, (title, value) in enumerate([("Commits", c["totalCommitContributions"]),
                                   ("Pull requests", c["totalPullRequestContributions"]),
                                   ("Issues opened", c["totalIssueContributions"]),
                                   ("Stars received · all time", stars)]):
    label(36, 158+i*35, title)
    label(330, 158+i*35, value, 17, "#82aaff", "end", 700)
label(398, 156, "Most used languages", 17, "#82aaff", weight=700)
x = 398
top = languages.most_common(6)
if len(languages) > 6:
    top = top[:5] + [("Other", sum(languages.values()) - sum(n for _, n in top[:5]))]
for i, (name, count) in enumerate(top):
    ratio = count / sum(languages.values())
    color = colors.get(name, "#aaa")
    svg.append(f'<rect x="{x:.2f}" y="172" width="{364*ratio:.2f}" height="9" fill="{color}"/>')
    x += 364*ratio
    cx, cy = 404 + 191*(i%2), 206 + 27*(i//2)
    svg.append(f'<circle cx="{cx}" cy="{cy}" r="5" fill="{color}"/>')
    label(cx+12, cy+5, f"{name} {ratio:.1%}", 13)
svg.append("</svg>")
Path("images").mkdir(exist_ok=True)
Path("images/stats.svg").write_text("\n".join(svg)+"\n", encoding="utf-8")
