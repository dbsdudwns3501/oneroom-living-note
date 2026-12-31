#!/usr/bin/env python3
"""원룸 리빙 노트 정적 사이트 빌더.

사용법:
    python3 scripts/build.py
    python3 scripts/build.py --base-url https://blog.ctrd.co.kr

content/site.json     사이트 설정·카테고리
content/posts.json    글 메타데이터(제목·설명·FAQ·관련 글)
content/posts/{slug}.body.html   글 본문 HTML 조각

생성 파일:
    index.html, about/index.html, posts/{slug}/index.html
    sitemap.xml, robots.txt, rss.xml, llms.txt
"""
from __future__ import annotations

import argparse
import html
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
KST = timezone(timedelta(hours=9))

TYPE_LABEL = {"info": "순수 정보성", "promo": "제휴 글"}


def esc(value: str) -> str:
    return html.escape(value or "", quote=True)


def e(value: str) -> str:
    return html.escape(value or "", quote=False)


def strip_tags(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", value or "")).strip()


def fmt_date_ko(date_str: str) -> str:
    d = datetime.strptime(date_str, "%Y-%m-%d")
    return f"{d.year}년 {d.month}월 {d.day}일"


def rfc822(iso: str) -> str:
    dt = datetime.fromisoformat(iso)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KST)
    return dt.astimezone(KST).strftime("%a, %d %b %Y %H:%M:%S %z")


def load_config() -> tuple[dict, list[dict]]:
    site = json.loads((CONTENT / "site.json").read_text(encoding="utf-8"))
    posts = json.loads((CONTENT / "posts.json").read_text(encoding="utf-8"))
    posts.sort(key=lambda p: p["publishedAt"], reverse=True)
    return site, posts


def category_map(site: dict) -> dict:
    return {c["slug"]: c for c in site["categories"]}


def build_toc(body_html: str) -> tuple[str, str]:
    """본문의 h2/h3에서 목차를 만들고, id가 없는 제목에는 id를 붙인다."""
    counter = {"h2": 0, "h3": 0}
    toc_items: list[tuple[int, str, str]] = []

    def add_id(match: re.Match) -> str:
        tag, attrs, text = match.group(1), match.group(2), match.group(3)
        m = re.search(r'id="([^"]+)"', attrs)
        if m:
            hid = m.group(1)
        else:
            counter[tag] += 1
            base = "sec" if tag == "h2" else "sub"
            hid = f"{base}-{counter[tag]}"
            attrs = f' id="{hid}"{attrs}'
        if tag == "h2":
            counter["h3"] = 0
        toc_items.append((2 if tag == "h2" else 3, hid, strip_tags(text)))
        return f"<{tag}{attrs}>{text}</{tag}>"

    body = re.sub(r"<(h2|h3)([^>]*)>(.*?)</\1>", add_id, body_html, flags=re.S)

    lines = ['<nav class="toc" aria-label="이 글의 목차">', '<p class="toc-title">이 글의 목차</p>', "<ol>"]
    open_sub = False
    for idx, (level, hid, text) in enumerate(toc_items):
        if level == 2:
            if open_sub:
                lines.append("</ol></li>")
                open_sub = False
            lines.append(f'<li class="toc-h2"><a href="#{hid}">{esc(text)}</a>')
            # 다음 항목이 h3이면 하위 목록을 연다
            if idx + 1 < len(toc_items) and toc_items[idx + 1][0] == 3:
                lines.append("<ol>")
                open_sub = True
            else:
                lines.append("</li>")
        else:
            if not open_sub:
                lines.append('<li class="toc-h2 toc-plain"><ol>')
                open_sub = True
            lines.append(f'<li class="toc-h3"><a href="#{hid}">{esc(text)}</a></li>')
    if open_sub:
        lines.append("</ol></li>")
    lines.append("</ol>")
    lines.append("</nav>")
    return "\n".join(lines), body


def jsonld_script(blocks: list[dict]) -> str:
    out = []
    for block in blocks:
        data = json.dumps(block, ensure_ascii=False, indent=2).replace("</", "<\\/")
        out.append(f'<script type="application/ld+json">\n{data}\n</script>')
    return "\n".join(out)


def header_html(rel: str, active: str) -> str:
    def cls(name: str) -> str:
        return ' class="is-active" aria-current="page"' if active == name else ""

    return f"""<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="{rel}index.html" aria-label="원룸 리빙 노트 홈">
      <img class="brand-mark" src="{rel}assets/favicon.svg" width="38" height="38" alt="">
      <span class="brand-text"><strong>원룸 리빙 노트</strong><small>ONEROOM LIVING NOTE</small></span>
    </a>
    <nav class="site-nav" aria-label="주요 메뉴">
      <a href="{rel}index.html"{cls("home")}>홈</a>
      <a href="{rel}index.html#posts">글</a>
      <a href="{rel}about/index.html"{cls("about")}>소개</a>
    </nav>
  </div>
</header>"""


def footer_html(rel: str) -> str:
    year = datetime.now(KST).year
    return f"""<footer class="site-footer">
  <div class="wrap footer-inner">
    <div class="footer-brand">
      <p class="footer-name">원룸 리빙 노트</p>
      <p class="footer-desc">좁은 원룸에서도 살기 좋게, 자취 살림의 기준을 정리합니다.</p>
    </div>
    <nav class="footer-nav" aria-label="바닥글 메뉴">
      <a href="{rel}index.html">홈</a>
      <a href="{rel}index.html#posts">최신 글</a>
      <a href="{rel}about/index.html">소개</a>
      <a href="{rel}about/index.html#disclosure">제휴 안내</a>
      <a href="{rel}rss.xml">RSS</a>
    </nav>
    <p class="footer-note">제휴 링크가 있는 글에는 광고·제휴 관계를 먼저 밝힙니다. 제휴·광고 운영 방식은 <a href="{rel}about/index.html#disclosure">제휴 안내</a>에서 확인할 수 있습니다.</p>
    <p class="footer-copy">© {year} 원룸 리빙 노트 · GitHub Pages</p>
  </div>
</footer>"""


def page(
    *,
    site: dict,
    title: str,
    description: str,
    rel: str,
    path: str,
    body_class: str,
    header: str,
    footer: str,
    main: str,
    og_type: str = "website",
    og_title: str | None = None,
    og_image_path: str = "assets/img/og-default.jpg",
    jsonld: list[dict] | None = None,
    progress: bool = False,
) -> str:
    base = site["base_url"].rstrip("/")
    canonical = f"{base}/{path.lstrip('/')}" if path else f"{base}/"
    og_image = f"{base}/{og_image_path.lstrip('/')}"
    ld = jsonld_script(jsonld or [])
    progress_html = '<div class="read-progress" aria-hidden="true"></div>\n' if progress else ""
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{esc(canonical)}">
<meta name="theme-color" content="#fbf8f3">
<link rel="icon" href="{rel}assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{rel}assets/style.css">
<link rel="alternate" type="application/rss+xml" title="원룸 리빙 노트 RSS" href="{rel}rss.xml">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="원룸 리빙 노트">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{esc(og_title or title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(og_image)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(og_title or title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{esc(og_image)}">
{ld}
</head>
<body class="{body_class}">
{progress_html}<a class="skip-link" href="#main">본문 바로가기</a>
{header}
<main id="main">
{main}
</main>
{footer}
<script src="{rel}assets/app.js" defer></script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# index.html
# ---------------------------------------------------------------------------
def render_card(post: dict, cats: dict) -> str:
    cat = cats[post["category"]]
    type_cls = "badge-info" if post.get("type", "info") == "info" else "badge-promo"
    type_label = TYPE_LABEL.get(post.get("type", "info"), "정보성")
    href = f"posts/{post['slug']}/index.html"
    title = post.get("shortTitle") or post["title"]
    return f"""      <article class="post-card" data-category="{post['category']}">
        <div class="post-card-media">
          <img src="{esc(post['image'])}" alt="{esc(post['imageAlt'])}" width="1200" height="675" loading="lazy">
        </div>
        <div class="post-card-body">
          <div class="post-card-top">
            <span class="badge badge-cat">{esc(cat['name'])}</span>
            <span class="badge {type_cls}">{type_label}</span>
          </div>
          <h3 class="post-card-title"><a class="post-card-link" href="{href}">{esc(title)}</a></h3>
          <p class="post-card-excerpt">{esc(post['excerpt'])}</p>
          <p class="post-card-meta"><time datetime="{post['date']}">{fmt_date_ko(post['date'])}</time><span aria-hidden="true">·</span><span>읽는 시간 {post['readingMinutes']}분</span></p>
        </div>
      </article>"""


def build_index(site: dict, posts: list[dict]) -> str:
    cats = category_map(site)
    counts = {slug: 0 for slug in cats}
    for p in posts:
        counts[p["category"]] = counts.get(p["category"], 0) + 1

    filter_buttons = [
        f'<button class="filter-btn is-active" type="button" data-filter="all" aria-pressed="true">전체 <span class="filter-count">{len(posts)}</span></button>'
    ]
    for c in site["categories"]:
        filter_buttons.append(
            f'<button class="filter-btn" type="button" id="cat-{c["slug"]}" data-filter="{c["slug"]}" aria-pressed="false">{esc(c["name"])} <span class="filter-count">{counts.get(c["slug"], 0)}</span></button>'
        )

    cards = "\n".join(render_card(p, cats) for p in posts)

    cat_cards = []
    for i, c in enumerate(site["categories"], start=1):
        n = counts.get(c["slug"], 0)
        cat_cards.append(
            f"""        <a class="category-card" href="#cat-{c['slug']}" data-cat-jump="{c['slug']}">
          <span class="category-num">{i:02d}</span>
          <h3 class="category-name">{esc(c['name'])}</h3>
          <p class="category-desc">{esc(c['desc'])}</p>
          <span class="category-count">{n}편의 글</span>
        </a>"""
        )

    main = f"""<section class="hero">
  <div class="wrap hero-grid">
    <div class="hero-copy">
      <p class="eyebrow">ONEROOM LIVING NOTE</p>
      <h1>좁은 원룸에서도<br>살기 좋게, 자취 살림의 기준</h1>
      <p class="hero-lead">원룸·자취 생활용품을 고르고, 쓰고, 관리하는 방법을 정리합니다. 제휴 링크 없는 정보성 글과 대가성 문구를 표시한 제휴 글을 구분해 발행합니다.</p>
      <div class="hero-actions">
        <a class="btn btn-primary" href="#posts">최신 글 보기</a>
        <a class="btn btn-ghost" href="about/index.html">편집 기준</a>
      </div>
    </div>
    <aside class="hero-note" aria-label="원룸 리빙 노트의 원칙">
      <p class="note-title">이 블로그의 세 가지 원칙</p>
      <ul class="note-list">
        <li><span class="note-num">01</span><div><strong>정보성 글에는 제휴 링크 0</strong><p>구매 없이도 도움이 되는 내용만 담습니다.</p></div></li>
        <li><span class="note-num">02</span><div><strong>확인한 것만, 확인한 날짜와 함께</strong><p>제조사 안내와 공식 자료를 확인해 적습니다.</p></div></li>
        <li><span class="note-num">03</span><div><strong>제휴 글은 대가성을 먼저 밝힙니다</strong><p>상·하단 대가성 문구와 링크 표시를 지킵니다.</p></div></li>
      </ul>
    </aside>
  </div>
</section>

<section class="section wrap" id="posts" aria-labelledby="posts-title">
  <div class="section-head">
    <div>
      <p class="eyebrow">LATEST</p>
      <h2 id="posts-title">최신 글</h2>
    </div>
    <p class="section-count" id="post-count" aria-live="polite">전체 {len(posts)}편</p>
  </div>
  <div class="filter-bar" role="group" aria-label="카테고리 필터">
    {' '.join(filter_buttons)}
  </div>
  <div class="post-grid" id="post-grid">
{cards}
  </div>
  <p class="empty-state" id="empty-state" hidden>이 카테고리의 글은 아직 준비 중입니다. 곧 첫 글이 올라옵니다. <button class="filter-btn" type="button" data-filter-reset>전체 글 보기</button></p>
</section>

<section class="section wrap" id="categories" aria-labelledby="categories-title">
  <div class="section-head">
    <div>
      <p class="eyebrow">CATEGORIES</p>
      <h2 id="categories-title">다루는 주제</h2>
    </div>
    <p class="section-desc">원룸·자취 생활에 필요한 다섯 갈래로 글을 나눕니다.</p>
  </div>
  <div class="category-grid">
{chr(10).join(cat_cards)}
  </div>
</section>

<section class="principles-band" aria-labelledby="principles-title">
  <div class="wrap">
    <div class="section-head">
      <div>
        <p class="eyebrow">HOW WE WRITE</p>
        <h2 id="principles-title">글을 쓰는 방식</h2>
      </div>
    </div>
    <div class="principles-grid">
      <div class="principle">
        <h3>직접 확인한 것만</h3>
        <p>제품의 가격·스펙·하중은 임의로 만들지 않고, 제조사 공식 안내와 판매처 표기처럼 확인한 값만 확인한 날짜와 함께 적습니다.</p>
      </div>
      <div class="principle">
        <h3>써 보지 않은 제품은 써 본 것처럼 쓰지 않습니다</h3>
        <p>직접 사용한 후기가 아니면 그 사실을 밝히고, 장점과 함께 아쉬운 점과 맞지 않는 사용자도 안내합니다.</p>
      </div>
      <div class="principle">
        <h3>기존 글과 겹치지 않게</h3>
        <p>이미 다룬 검색 의도와 겹치는 글은 다시 쓰지 않습니다. 새 글은 새 질문에 답합니다.</p>
      </div>
    </div>
  </div>
</section>"""

    base = site["base_url"].rstrip("/")
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": site["name"],
            "alternateName": site["tagline"],
            "url": f"{base}/",
            "description": site["description"],
            "inLanguage": "ko-KR",
        },
        {
            "@context": "https://schema.org",
            "@type": "Blog",
            "name": site["name"],
            "url": f"{base}/",
            "description": site["description"],
            "inLanguage": "ko-KR",
            "blogPost": [
                {
                    "@type": "BlogPosting",
                    "headline": p["title"],
                    "url": f"{base}/posts/{p['slug']}/",
                    "datePublished": p["publishedAt"],
                    "image": f"{base}/{p['image']}",
                }
                for p in posts
            ],
        },
    ]

    return page(
        site=site,
        title=f"{site['name']} — {site['tagline']}",
        description=site["description"],
        rel="",
        path="",
        body_class="page-home",
        header=header_html("", "home"),
        footer=footer_html(""),
        main=main,
        jsonld=jsonld,
    )


# ---------------------------------------------------------------------------
# posts/{slug}/index.html
# ---------------------------------------------------------------------------
def build_post(site: dict, post: dict) -> str:
    cats = category_map(site)
    cat = cats[post["category"]]
    body_src = (CONTENT / "posts" / f"{post['slug']}.body.html").read_text(encoding="utf-8")
    toc_html, body_html = build_toc(body_src)

    base = site["base_url"].rstrip("/")
    canonical = f"{base}/posts/{post['slug']}/"
    type_cls = "badge-info" if post.get("type", "info") == "info" else "badge-promo"
    type_label = TYPE_LABEL.get(post.get("type", "info"), "정보성")

    related = []
    for r in post.get("related", []):
        related.append(
            f"""        <a class="related-card" href="{esc(r['href'])}">
          <span class="related-label">{esc(r['label'])}</span>
          <strong class="related-title">{esc(r['title'])}</strong>
          <span class="related-desc">{esc(r['desc'])}</span>
        </a>"""
        )

    main = f"""<div class="post-page">
  <div class="wrap">
    <nav class="breadcrumb" aria-label="브레드크럼">
      <ol>
        <li><a href="../../index.html">홈</a></li>
        <li><a href="../../index.html#cat-{post['category']}">{esc(cat['name'])}</a></li>
        <li aria-current="page">{esc(post.get('shortTitle') or post['title'])}</li>
      </ol>
    </nav>
  </div>

  <header class="wrap post-header">
    <div class="post-badges">
      <span class="badge badge-cat">{esc(cat['name'])}</span>
      <span class="badge {type_cls}">{type_label}</span>
    </div>
    <h1 class="post-title">{esc(post['title'])}</h1>
    <p class="post-dek">{esc(post['excerpt'])}</p>
    <p class="post-meta">
      <time datetime="{post['publishedAt']}">{fmt_date_ko(post['date'])}</time>
      <span aria-hidden="true">·</span>
      <span>읽는 시간 약 {post['readingMinutes']}분</span>
      <span aria-hidden="true">·</span>
      <span>{esc(site['name'])}</span>
    </p>
  </header>

  <figure class="wrap post-hero">
    <img src="../../{esc(post['image'])}" alt="{esc(post['imageAlt'])}" width="1200" height="675" fetchpriority="high">
    <figcaption>{esc(post['imageCaption'])}</figcaption>
  </figure>

  <div class="wrap post-layout">
    <aside class="post-aside">
      {toc_html}
      <div class="aside-note">
        <p>이 글은 <strong>순수 정보성 글</strong>입니다. 제휴 링크 없이 작성했습니다.</p>
      </div>
    </aside>
    <article class="post-body">
{body_html}
    </article>
  </div>

  <section class="wrap post-related" aria-labelledby="related-title">
    <div class="section-head">
      <div>
        <p class="eyebrow">KEEP READING</p>
        <h2 id="related-title">이어서 볼 거리</h2>
      </div>
    </div>
    <div class="related-grid">
{chr(10).join(related)}
    </div>
    <p class="back-home"><a class="btn btn-ghost" href="../../index.html">← 원룸 리빙 노트 홈으로</a></p>
  </section>
</div>"""

    article_ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": post["title"],
        "description": post["description"],
        "image": [f"{base}/{post['image']}"],
        "datePublished": post["publishedAt"],
        "dateModified": f"{post['updatedAt']}T14:00:00+09:00",
        "author": {"@type": "Organization", "name": site["name"], "url": f"{base}/"},
        "publisher": {
            "@type": "Organization",
            "name": site["name"],
            "logo": {"@type": "ImageObject", "url": f"{base}/assets/img/og-default.jpg"},
        },
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
        "inLanguage": "ko-KR",
        "articleSection": cat["name"],
        "keywords": ", ".join(post.get("keywords", [])),
        "isAccessibleForFree": True,
        "url": canonical,
    }
    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": item["q"],
                "acceptedAnswer": {"@type": "Answer", "text": item["a"]},
            }
            for item in post.get("faq", [])
        ],
    }
    breadcrumb_ld = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "홈", "item": f"{base}/"},
            {
                "@type": "ListItem",
                "position": 2,
                "name": cat["name"],
                "item": f"{base}/#cat-{post['category']}",
            },
            {
                "@type": "ListItem",
                "position": 3,
                "name": post.get("shortTitle") or post["title"],
                "item": canonical,
            },
        ],
    }

    return page(
        site=site,
        title=f"{post['title']} | {site['name']}",
        description=post["description"],
        rel="../../",
        path=f"posts/{post['slug']}/",
        body_class="page-post",
        header=header_html("../../", ""),
        footer=footer_html("../../"),
        main=main,
        og_type="article",
        og_title=post["title"],
        og_image_path=post["image"],
        jsonld=[article_ld, faq_ld, breadcrumb_ld],
        progress=True,
    )


# ---------------------------------------------------------------------------
# about/index.html
# ---------------------------------------------------------------------------
def build_about(site: dict) -> str:
    cats = site["categories"]
    cat_rows = "\n".join(
        f"""          <tr><th scope="row">{esc(c['name'])}</th><td>{esc(c['desc'])}</td></tr>"""
        for c in cats
    )
    base = site["base_url"].rstrip("/")
    main = f"""<div class="page-about">
  <section class="wrap page-hero">
    <p class="eyebrow">ABOUT</p>
    <h1>원룸 리빙 노트 소개</h1>
    <p class="page-lead">좁은 원룸에서도 살기 좋게. 원룸·자취 생활용품을 고르고, 쓰고, 관리하는 기준을 정리하는 매거진 블로그입니다.</p>
  </section>

  <div class="wrap prose-layout">
    <article class="prose">
      <h2 id="about-blog">어떤 블로그인가요</h2>
      <p>원룸 리빙 노트는 원룸과 자취방에서 실제로 부딪히는 살림 문제를 다룹니다. 결로와 곰팡이, 실내 건조, 좁은 수납, 원룸에 들어가는 소형가전처럼 큰 집과는 조건이 다른 문제들을 제조사 안내와 공식 자료를 확인해 정리합니다.</p>
      <p>모든 글에는 <strong>확인한 날짜</strong>를 남기고, 제품의 가격·스펙·하중처럼 바뀔 수 있는 값은 임의로 만들어 쓰지 않습니다. 직접 사용한 후기가 아니면 그 사실을 밝힙니다.</p>

      <h2 id="about-topics">다루는 주제</h2>
      <div class="table-wrap">
        <table>
          <caption>원룸 리빙 노트의 다섯 카테고리</caption>
          <thead><tr><th scope="col">카테고리</th><th scope="col">내용</th></tr></thead>
          <tbody>
{cat_rows}
          </tbody>
        </table>
      </div>

      <h2 id="about-editorial">편집 기준</h2>
      <ol class="principles-list">
        <li><strong>벗어나는 주제는 쓰지 않습니다.</strong> 원룸·자취 생활과 무관한 글은 발행하지 않습니다.</li>
        <li><strong>정보성 글은 구매 없이도 도움이 되게 씁니다.</strong> 순수 정보성 글에는 제휴 링크와 대가성 문구를 넣지 않습니다.</li>
        <li><strong>제휴 글은 장점만 쓰지 않습니다.</strong> 단점, 구매 시 주의사항, 맞지 않는 사용자까지 안내합니다.</li>
        <li><strong>써 보지 않은 제품을 써 본 것처럼 쓰지 않습니다.</strong> 직접 사용한 후기가 아니면 그 사실을 밝힙니다.</li>
        <li><strong>같은 검색 의도의 글을 반복하지 않습니다.</strong> 새 글은 새 질문에 답합니다.</li>
        <li><strong>가격·스펙·하중을 임의로 만들지 않습니다.</strong> 확인한 값만 출처와 확인 날짜를 함께 적습니다.</li>
        <li><strong>AI 이미지는 AI 이미지라고 표시합니다.</strong> 연출 이미지에는 ‘AI 생성’ 문구를 붙이고 실제 제품 사진처럼 쓰지 않습니다.</li>
        <li><strong>발행 전 점검합니다.</strong> 제목·본문·링크·중복 여부와 이미지 출력을 확인한 뒤 올립니다.</li>
      </ol>

      <h2 id="disclosure">제휴·광고 안내</h2>
      <div class="disclosure-box">
        <p>이 블로그는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받을 수 있습니다.</p>
      </div>
      <p>원룸 리빙 노트에는 두 종류의 글이 있습니다.</p>
      <ul>
        <li><span class="badge badge-info">순수 정보성</span> 구매 없이도 도움이 되는 관리법·사용법·기준을 다루며, 제휴 링크와 대가성 문구를 넣지 않습니다.</li>
        <li><span class="badge badge-promo">제휴 글</span> 제품을 소개·비교하는 글입니다. 본문 상단과 하단에 대가성 문구를 표시하고, 제휴 링크에는 <code>rel="sponsored noopener noreferrer"</code>를 적용합니다. 제휴 링크는 지정된 쿠팡 파트너스 채널을 통해서만 만듭니다.</li>
      </ul>
      <p>가격과 할인율, 재고는 시점에 따라 달라집니다. 결제 전에는 판매 페이지의 최신 정보를 확인해 주세요.</p>

      <h2 id="disclaimer">면책 안내</h2>
      <p>이 블로그의 글은 일반적인 정보 제공을 목적으로 합니다. 제품 설치·사용은 각 제조사의 설명서와 안전 안내를 우선으로 하고, 임대 원룸의 원상복구·시설 변경은 임대차 계약과 관리사무소 안내를 기준으로 판단해 주세요. 글의 내용은 확인 시점 기준이며, 바뀐 내용은 날짜를 갱신해 반영합니다.</p>
    </article>
  </div>
</div>"""

    about_ld = {
        "@context": "https://schema.org",
        "@type": "AboutPage",
        "name": "원룸 리빙 노트 소개",
        "url": f"{base}/about/",
        "description": site["description"],
        "inLanguage": "ko-KR",
        "isPartOf": {"@type": "WebSite", "name": site["name"], "url": f"{base}/"},
    }

    return page(
        site=site,
        title=f"소개 · 편집 기준 · 제휴 안내 | {site['name']}",
        description="원룸 리빙 노트가 무엇을 다루고, 어떤 기준으로 글을 쓰고 검증하는지, 제휴 링크와 대가성 문구를 어떻게 운영하는지 안내합니다.",
        rel="../",
        path="about/",
        body_class="page-about",
        header=header_html("../", "about"),
        footer=footer_html("../"),
        main=main,
        jsonld=[about_ld],
    )


# ---------------------------------------------------------------------------
# feeds
# ---------------------------------------------------------------------------
def build_sitemap(site: dict, posts: list[dict]) -> str:
    base = site["base_url"].rstrip("/")
    latest = max([p["updatedAt"] for p in posts] or [datetime.now(KST).strftime("%Y-%m-%d")])
    urls = [
        f"""  <url>
    <loc>{base}/</loc>
    <lastmod>{latest}</lastmod>
    <changefreq>daily</changefreq>
    <priority>1.0</priority>
  </url>""",
        f"""  <url>
    <loc>{base}/about/</loc>
    <lastmod>{latest}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.5</priority>
  </url>""",
    ]
    for p in posts:
        urls.append(
            f"""  <url>
    <loc>{base}/posts/{p['slug']}/</loc>
    <lastmod>{p['updatedAt']}</lastmod>
    <changefreq>monthly</changefreq>
    <priority>0.8</priority>
  </url>"""
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )


def build_robots(site: dict) -> str:
    base = site["base_url"].rstrip("/")
    return f"""User-agent: *
Allow: /

Sitemap: {base}/sitemap.xml
"""


def build_rss(site: dict, posts: list[dict]) -> str:
    base = site["base_url"].rstrip("/")
    cats = category_map(site)
    items = []
    for p in posts:
        link = f"{base}/posts/{p['slug']}/"
        items.append(
            f"""    <item>
      <title>{e(p['title'])}</title>
      <link>{link}</link>
      <guid isPermaLink="true">{link}</guid>
      <pubDate>{rfc822(p['publishedAt'])}</pubDate>
      <category>{e(cats[p['category']]['name'])}</category>
      <description>{e(p['excerpt'])}</description>
    </item>"""
        )
    last = rfc822(posts[0]["publishedAt"]) if posts else rfc822(datetime.now(KST).isoformat())
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{e(site['name'])}</title>
    <link>{base}/</link>
    <atom:link href="{base}/rss.xml" rel="self" type="application/rss+xml"/>
    <description>{e(site['description'])}</description>
    <language>ko</language>
    <lastBuildDate>{last}</lastBuildDate>
{chr(10).join(items)}
  </channel>
</rss>
"""


def build_llms(site: dict, posts: list[dict]) -> str:
    base = site["base_url"].rstrip("/")
    cats = category_map(site)
    lines = [
        f"# {site['name']}",
        "",
        f"> {site['description']}",
        "",
        f"사이트 주소: {base}/",
        f"기본 언어: 한국어 (ko-KR)",
        "",
        "## 사이트 안내",
        f"- [원룸 리빙 노트 홈]({base}/): 최신 글, 카테고리 필터, 다루는 주제",
        f"- [블로그 소개·편집 기준·제휴 안내]({base}/about/): 편집 원칙, 정보성 글과 제휴 글 구분, 제휴 고지",
        f"- [RSS 피드]({base}/rss.xml)",
        f"- [사이트맵]({base}/sitemap.xml)",
        "",
        "## 카테고리",
    ]
    for c in site["categories"]:
        lines.append(f"- {c['name']}: {c['desc']}")
    lines += ["", "## 글 목록"]
    for p in posts:
        cat = cats[p["category"]]
        lines.append(
            f"- [{p['title']}]({base}/posts/{p['slug']}/) — {cat['name']} · {fmt_date_ko(p['date'])} · {p['description']}"
        )
    lines += [
        "",
        "## 인용 시 안내",
        "- 각 글의 확인 날짜와 출처를 함께 밝혀 주세요.",
        "- 제품 가격·재고처럼 바뀌는 값은 작성 시점 기준이므로 최신 판매 페이지를 확인해야 합니다.",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="원룸 리빙 노트 정적 사이트 빌드")
    parser.add_argument("--base-url", help="사이트 기준 URL(예: https://blog.ctrd.co.kr). 지정하면 content/site.json 에 저장됩니다.")
    args = parser.parse_args()

    site, posts = load_config()
    if args.base_url:
        site["base_url"] = args.base_url.rstrip("/")
        (CONTENT / "site.json").write_text(
            json.dumps(site, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    site["base_url"] = site["base_url"].rstrip("/")

    (ROOT / "index.html").write_text(build_index(site, posts), encoding="utf-8")

    (ROOT / "about").mkdir(exist_ok=True)
    (ROOT / "about" / "index.html").write_text(build_about(site), encoding="utf-8")

    for p in posts:
        d = ROOT / "posts" / p["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(build_post(site, p), encoding="utf-8")

    (ROOT / "sitemap.xml").write_text(build_sitemap(site, posts), encoding="utf-8")
    (ROOT / "robots.txt").write_text(build_robots(site), encoding="utf-8")
    (ROOT / "rss.xml").write_text(build_rss(site, posts), encoding="utf-8")
    (ROOT / "llms.txt").write_text(build_llms(site, posts), encoding="utf-8")

    print(f"built {len(posts)} post(s) · base_url={site['base_url']}")


if __name__ == "__main__":
    main()
