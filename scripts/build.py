#!/usr/bin/env python3
"""에이드 수학 공부방 공개 홈페이지 정적 빌드 스크립트.

하는 일
1. 네이버 블로그 RSS(`https://rss.blog.naver.com/mathwithconfidence.xml`)를 읽는다.
2. `data/posts.json`에 **기존 글과 병합해 제한 없이 계속 누적**한다(최신순 정렬).
   RSS는 최근 50건만 주므로, 1~2년치 글을 잃지 않으려면 이 누적 병합이 핵심이다.
3. `data/posts.json`으로 `index.html`의 블로그 글 목록(`<article>` 카드), JSON-LD(`ItemList`),
   `sitemap.xml`을 **정적 HTML/XML로 직접 렌더링**한다.
   (JavaScript를 실행하지 않는 검색엔진·AI 크롤러도 글 목록을 그대로 읽을 수 있게 하기 위해서다.
    화면의 검색·주제 필터·더 보기·상세 패널은 `assets/app.js`가 맡는다.)

RSS 조회에 실패하면 저장된 `data/posts.json`을 그대로 써서 페이지를 다시 만든다
(블로그가 잠깐 막혀도 홈페이지가 비지 않게).
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(ROOT, "data", "posts.json")
TEMPLATE_PATH = os.path.join(ROOT, "templates", "index.template.html")
INDEX_PATH = os.path.join(ROOT, "index.html")
SITEMAP_PATH = os.path.join(ROOT, "sitemap.xml")

RSS_URL = "https://rss.blog.naver.com/mathwithconfidence.xml"
BLOG_URL = "https://blog.naver.com/mathwithconfidence"
PLACE_URL = "https://map.naver.com/p/entry/place/1019078278"
SITE_URL = "https://lovesky974666-ai.github.io/"
RSS_TIMEOUT = 20
LD_MAX_POSTS = 100  # JSON-LD ItemList에 넣을 최근 글 수(전체 글 수는 numberOfItems로 따로 적는다)

KST = timezone(timedelta(hours=9))
WEEKDAYS_KO = ["월", "화", "수", "목", "금", "토", "일"]

# ---------------------------------------------------------------------------
# 주제 분류 (전체 · 시험 대비 · 오답/습관 · 초등/예비중)
# ---------------------------------------------------------------------------
EXAM_KEYWORDS = [
    "시험", "기말", "중간고사", "내신", "수행", "서술형", "답안지",
    "모의고사", "학기말", "정기시험", "D-", "시간이 없", "시간 관리", "시간관리",
]
HABIT_KEYWORDS = [
    "오답", "습관", "계산", "실수", "연습장", "노트", "해설지", "복습", "예습",
    "난이도", "공부법", "진도", "문장제", "끄덕", "집중", "기초", "응원",
    "멈추", "점수가 오르지", "성적",
]
ELEM_KEYWORDS = [
    "초등", "예비 중", "예비중", "6학년", "중1", "소인수분해",
    "초등단위", "전환기", "겨울방학", "비와 비율",
]
ELEM_TAGS = {
    "초등도형", "초등단위", "예비중수학", "중1수학", "비와비율",
    "겨울방학수학", "초등중등수학",
}
TOPIC_LABELS = {"exam": "시험 대비", "habit": "오답/습관", "elem": "초등/예비중"}


def classify_topics(title: str, category: str, tags: list[str]) -> list[str]:
    """글 제목·태그·카테고리만 보고 주제를 붙인다(요약문의 우연한 단어로 섞이지 않게)."""
    blob = " ".join([title or "", " ".join(tags or [])])
    topics = []
    if any(k in blob for k in EXAM_KEYWORDS):
        topics.append("exam")
    if any(k in blob for k in HABIT_KEYWORDS) or (category or "") == "오답노트":
        topics.append("habit")
    if any(k in blob for k in ELEM_KEYWORDS) or any(t in ELEM_TAGS for t in (tags or [])):
        topics.append("elem")
    return topics


# ---------------------------------------------------------------------------
# RSS 파싱
# ---------------------------------------------------------------------------
def clean_text(value: str | None) -> str:
    text = html.unescape(value or "")
    text = text.replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def make_summary(description: str | None) -> str:
    text = description or ""
    text = re.sub(r"<img[^>]*>", " ", text, flags=re.I)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text, flags=re.I | re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = clean_text(text)
    # 네이버 RSS는 본문을 잘라 "......." 로 끝낸다 → 말줄임표 하나로 정리
    text = re.sub(r"\.{3,}\s*$", "…", text)
    return text


def parse_item(item: ET.Element) -> dict | None:
    title = clean_text(item.findtext("title"))
    link = clean_text(item.findtext("link"))
    guid = clean_text(item.findtext("guid"))
    if link:
        link = link.split("?")[0]
    elif guid:
        link = guid.split("?")[0]
    if not link and not title:
        return None

    match = re.search(r"/(\d+)/?$", link or guid)
    post_id = match.group(1) if match else re.sub(r"\W+", "-", guid or link)[-40:]

    pub_raw = clean_text(item.findtext("pubDate"))
    try:
        dt = parsedate_to_datetime(pub_raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        kst = dt.astimezone(KST)
        ts = int(kst.timestamp())
        date_iso = kst.strftime("%Y-%m-%d")
        date_str = kst.strftime("%Y.%m.%d")
        date_label = "%d년 %d월 %d일 (%s)" % (
            kst.year, kst.month, kst.day, WEEKDAYS_KO[kst.weekday()]
        )
        time_str = kst.strftime("%H:%M")
    except Exception:
        ts = 0
        date_iso = ""
        date_str = pub_raw[:16]
        date_label = pub_raw[:16]
        time_str = ""

    category = clean_text(item.findtext("category")) or "블로그"
    raw_tags = clean_text(item.findtext("tag"))
    tags: list[str] = []
    for tag in raw_tags.split(","):
        tag = tag.strip().lstrip("#")
        if tag and tag not in tags:
            tags.append(tag)

    summary = make_summary(item.findtext("description"))

    return {
        "id": post_id,
        "title": title,
        "link": link or guid,
        "date": date_iso,
        "date_str": date_str,
        "date_label": date_label,
        "time_str": time_str,
        "ts": ts,
        "category": category,
        "tags": tags,
        "summary": summary,
        "topics": classify_topics(title, category, tags),
    }


def fetch_rss_posts() -> list[dict]:
    req = urllib.request.Request(
        RSS_URL,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; AidMathHome/1.0; +%s)" % SITE_URL,
            "Accept": "application/xml,text/xml,*/*",
            "Cache-Control": "no-cache",
        },
    )
    with urllib.request.urlopen(req, timeout=RSS_TIMEOUT) as resp:
        raw = resp.read()
    root = ET.fromstring(raw)
    channel = root.find("channel")
    items = channel.findall("item") if channel is not None else []
    posts: list[dict] = []
    seen: set[str] = set()
    for item in items:
        post = parse_item(item)
        if not post or post["id"] in seen:
            continue
        seen.add(post["id"])
        posts.append(post)
    if not posts:
        raise ValueError("RSS에 글이 없습니다")
    return posts


# ---------------------------------------------------------------------------
# 누적 병합 · 저장
# ---------------------------------------------------------------------------
def read_store() -> dict | None:
    try:
        with open(DATA_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and isinstance(data.get("posts"), list):
            return data
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    return None


def merge_posts(store: dict | None, fresh: list[dict]) -> tuple[list[dict], int]:
    """기존 글을 지우지 않고 새 글만 덮어써 제한 없이 누적한다."""
    merged: dict[str, dict] = {}
    for post in (store or {}).get("posts", []):
        if isinstance(post, dict) and post.get("id"):
            merged[str(post["id"])] = post
    added = 0
    for post in fresh:
        if post["id"] not in merged:
            added += 1
        merged[str(post["id"])] = post
    posts = sorted(
        merged.values(),
        key=lambda p: (int(p.get("ts") or 0), str(p.get("id"))),
        reverse=True,
    )
    return posts, added


def write_store(posts: list[dict], ok: bool, error: str | None, previous: dict | None = None,
                changed: bool = True) -> dict:
    now = datetime.now(KST)
    prev_ok = bool((previous or {}).get("rss_ok"))
    # 새 글이 없고 RSS도 정상이면 "최근 반영" 시각을 그대로 둔다.
    # (그래야 바뀐 게 없을 때 파일이 달라지지 않아 불필요한 커밋이 생기지 않는다.)
    if previous and changed is False and ok and prev_ok:
        synced_at = previous.get("synced_at")
        synced_at_str = previous.get("synced_at_str") or ""
        synced_ts = int(previous.get("synced_ts") or 0)
    else:
        synced_at = now.isoformat(timespec="seconds")
        synced_at_str = now.strftime("%Y.%m.%d %H:%M")
        synced_ts = int(now.timestamp())
    store = {
        "synced_at": synced_at,
        "synced_at_str": synced_at_str,
        "synced_ts": synced_ts,
        "rss_ok": ok,
        "rss_error": error,
        "source": RSS_URL,
        "count": len(posts),
        "posts": posts,
    }
    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    tmp = DATA_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(store, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    os.replace(tmp, DATA_PATH)
    return store


# ---------------------------------------------------------------------------
# HTML 렌더링
# ---------------------------------------------------------------------------
def esc(value) -> str:
    return html.escape(str(value or ""), quote=True)


def split_title(title: str) -> tuple[str, str]:
    """글 제목 끝의 "(… 에이드 수학 공부방)" 꼬리를 떼어 카드에서 작게 보여 준다."""
    t = str(title or "")
    m = re.match(r"^(.*?)\s*(\([^()]{1,60}공부방\))\s*$", t)
    if m and len(m.group(1).strip()) >= 6:
        return m.group(1).strip(), m.group(2).strip()
    return t, ""


def render_card(post: dict) -> str:
    main, suffix = split_title(post.get("title", ""))
    tags = post.get("tags") or []
    topics = post.get("topics") or []
    topic_html = "".join(
        '<span class="topic-badge topic-%s">%s</span>' % (esc(k), esc(TOPIC_LABELS.get(k, k)))
        for k in topics
    )
    tags_html = "".join('<li class="tag">#%s</li>' % esc(t) for t in tags[:4])
    if len(tags) > 4:
        tags_html += '<li class="tag">+%d</li>' % (len(tags) - 4)
    search_blob = " ".join([
        post.get("title", ""),
        post.get("summary", ""),
        post.get("category", ""),
        " ".join(tags),
        " ".join(TOPIC_LABELS.get(k, k) for k in topics),
    ]).lower()

    return (
        '<article class="post" data-id="{id}" data-topics="{topics}" data-link="{link}"'
        ' data-title="{title}" data-date="{date_label}" data-time="{time}"'
        ' data-cat="{cat}" data-tags="{tags}" data-search="{search}">'
        '<div class="post-top">'
        '<time class="post-date" datetime="{iso}">{date_str}</time>'
        '<span class="post-cat">{cat}</span>'
        "</div>"
        '<h3 class="post-title">{main}{suffix_html}</h3>'
        '<p class="post-summary">{summary}</p>'
        '<div class="post-foot">'
        '<ul class="post-tags" aria-label="태그">{tags_html}</ul>'
        '<div class="post-topics">{topic_html}</div>'
        "</div>"
        '<button type="button" class="post-hit" data-open="{id}" aria-label="{main_attr} — 글 요약과 태그 보기"></button>'
        "</article>"
    ).format(
        id=esc(post.get("id", "")),
        topics=esc(" ".join(topics)),
        link=esc(post.get("link", "")),
        title=esc(post.get("title", "")),
        date_label=esc(post.get("date_label", "")),
        time=esc(post.get("time_str", "")),
        iso=esc(post.get("date", "")),
        date_str=esc(post.get("date_str", "")),
        cat=esc(post.get("category", "블로그")),
        tags=esc("|".join(tags)),
        search=esc(search_blob),
        main=esc(main),
        suffix_html=(' <span class="post-suffix">%s</span>' % esc(suffix)) if suffix else "",
        summary=esc(post.get("summary", "")),
        tags_html=tags_html,
        topic_html=topic_html,
        main_attr=esc(main),
    )


def render_itemlist_ld(posts: list[dict]) -> str:
    items = []
    for i, post in enumerate(posts[:LD_MAX_POSTS]):
        items.append({
            "@type": "ListItem",
            "position": i + 1,
            "item": {
                "@type": "BlogPosting",
                "headline": post.get("title", ""),
                "url": post.get("link", ""),
                "datePublished": post.get("date") or None,
                "keywords": ", ".join(post.get("tags") or []),
                "description": (post.get("summary") or "")[:300],
                "inLanguage": "ko",
                "author": {"@type": "Organization", "name": "에이드 수학 공부방"},
            },
        })
    if not items:
        return ""
    payload = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": "에이드 수학 공부방 블로그 글",
        "description": "용동중학교 옆 양지읍 수학 공부방이 매일 올리는 학습 칼럼·오답노트 기록",
        "numberOfItems": len(posts),
        "itemListOrder": "https://schema.org/ItemListOrderDescending",
        "itemListElement": items,
    }
    # JSON-LD 안에서 </script> 로 조기 종료되지 않게 막는다
    return json.dumps(payload, ensure_ascii=False, indent=1).replace("</", "<\\/")


def render_sitemap(posts: list[dict], build_date: str) -> str:
    latest = posts[0].get("date") if posts else ""
    lastmod = max([d for d in (latest, build_date) if d] or [build_date])
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        "  <url>\n"
        "    <loc>%s</loc>\n"
        "    <lastmod>%s</lastmod>\n"
        "    <changefreq>daily</changefreq>\n"
        "    <priority>1.0</priority>\n"
        "  </url>\n"
        "</urlset>\n"
    ) % (SITE_URL, lastmod)


def build() -> int:
    store = read_store()
    fresh: list[dict] = []
    error: str | None = None
    try:
        fresh = fetch_rss_posts()
    except Exception as exc:  # 네트워크·파싱 실패 → 저장된 글로 계속
        error = "%s: %s" % (type(exc).__name__, exc)

    posts, added = merge_posts(store, fresh)

    if not posts:
        print("[build] RSS도 저장된 글도 없습니다: %s" % error, file=sys.stderr)
        return 1
    if error and store is None:
        print("[build] 경고: RSS 조회 실패, 저장된 글이 없어 빌드할 수 없습니다: %s" % error,
              file=sys.stderr)
        return 1
    if error:
        print("[build] 경고: RSS 조회 실패 → 저장된 %d편으로 페이지를 만듭니다 (%s)"
              % (len(posts), error), file=sys.stderr)

    store = write_store(posts, ok=error is None, error=error, previous=store, changed=added > 0)
    now = datetime.now(KST)
    stamp = store.get("synced_at_str") or now.strftime("%Y.%m.%d %H:%M")
    content_date = (store.get("synced_at") or now.strftime("%Y-%m-%d"))[:10]

    topics_count = {k: 0 for k in TOPIC_LABELS}
    for post in posts:
        for key in post.get("topics") or []:
            if key in topics_count:
                topics_count[key] += 1

    if error:
        synced_note = "블로그 연결이 잠시 지연되어 저장된 글을 보여 드립니다 (최근 반영 %s)" % (
            store.get("synced_at_str") or ""
        )
    else:
        synced_note = "블로그 RSS 최근 반영 %s · 매일 10:15·15:15 자동 갱신" % (
            store.get("synced_at_str") or ""
        )

    template = open(TEMPLATE_PATH, "r", encoding="utf-8").read()
    out = template
    replacements = {
        "{{BLOG_CARDS}}": "\n".join(render_card(p) for p in posts),
        "{{COUNT}}": str(len(posts)),
        "{{COUNT_EXAM}}": str(topics_count["exam"]),
        "{{COUNT_HABIT}}": str(topics_count["habit"]),
        "{{COUNT_ELEM}}": str(topics_count["elem"]),
        "{{SYNCED_NOTE}}": esc(synced_note),
        "{{POSTS_LD}}": render_itemlist_ld(posts),
        "{{BUILD_DATE}}": content_date,
        "{{BUILD_STAMP}}": esc(stamp),
        "{{LATEST_TITLE}}": esc(posts[0].get("title", "")),
    }
    for key, value in replacements.items():
        out = out.replace(key, value)

    leftover = re.findall(r"\{\{[A-Z_]+\}\}", out)
    if leftover:
        print("[build] 경고: 치환되지 않은 자리표시자 %s" % sorted(set(leftover)), file=sys.stderr)

    with open(INDEX_PATH, "w", encoding="utf-8") as fh:
        fh.write(out)
    with open(SITEMAP_PATH, "w", encoding="utf-8") as fh:
        fh.write(render_sitemap(posts, content_date))

    print("[build] 완료: 글 %d편(새로 추가 %d편) · RSS %s · rss_ok=%s"
          % (len(posts), added, "정상" if not error else "실패", error is None))
    print("[build] 최신 글: %s" % posts[0].get("title", ""))
    print("[build] index.html %.1fKB · sitemap.xml · data/posts.json %.1fKB"
          % (os.path.getsize(INDEX_PATH) / 1024,
             os.path.getsize(DATA_PATH) / 1024))
    return 0


if __name__ == "__main__":
    sys.exit(build())
