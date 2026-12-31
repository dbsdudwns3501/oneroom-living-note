# 원룸 리빙 노트 (oneroom-living-note)

원룸·자취 생활용품 매거진 블로그를 GitHub Pages로 운영하는 정적 사이트입니다.

- 라이브(도메인 연결 전): <https://dbsdudwns3501.github.io/oneroom-living-note/>
- 목표 도메인: <https://blog.ctrd.co.kr/> (Cloudflare DNS CNAME 연결 후)
- 저장소: <https://github.com/dbsdudwns3501/oneroom-living-note>

## 폴더 구조

```
index.html                     홈 (최신 글 · 카테고리 필터 · 소개)
about/index.html               블로그 소개 · 편집 기준 · 제휴 안내
posts/{slug}/index.html        글 상세 (브레드크럼 · 목차 · 표 · FAQ · 관련 글 · JSON-LD)
assets/style.css               스타일 (시스템 한국어 폰트, 라이트 모드, 반응형)
assets/app.js                  카테고리 필터, 목차 하이라이트, 읽기 진행 막대
assets/img/                    대표 이미지 (WebP) · OG 이미지 (JPG)
content/site.json              사이트 설정·카테고리·기준 URL
content/posts.json             글 메타데이터 (제목·설명·FAQ·관련 글)
content/posts/{slug}.body.html 글 본문 HTML 조각
scripts/build.py               정적 사이트 빌더 (HTML · sitemap · rss · robots · llms)
sitemap.xml / robots.txt / rss.xml / llms.txt
CNAME.pending                  Cloudflare DNS 연결 후 CNAME 으로 이름을 바꿔 사용
```

## 새 글 추가하기

1. `content/posts/{slug}.body.html` 에 본문을 씁니다. `<h2 id="...">`, `<h3 id="...">` 를 쓰면 목차가 자동 생성됩니다.
2. `content/posts.json` 에 글 메타데이터를 추가합니다(슬러그, 제목, 카테고리, 날짜, 설명, 이미지, FAQ, 관련 글).
3. 대표 이미지를 `assets/img/` 에 넣고(경량 WebP 권장), AI 연출 이미지는 `imageAlt`·`imageCaption` 에 `AI 생성` 표시를 넣습니다.
4. 빌드 후 확인합니다.

```bash
python3 scripts/build.py
# 로컬 미리보기
python3 -m http.server 8000
```

## 콘텐츠 규칙

- 카테고리: `원룸 청소`, `빨래·건조`, `수납·공간 활용`, `소형가전`, `구매 전 비교`
- 순수 정보성 글(`"type": "info"`): 제휴 링크·대가성 문구 0. 구매 없이도 도움이 되는 내용만.
- 제휴 글(`"type": "promo"`): 상·하단 대가성 문구, 제휴 링크에 `rel="sponsored noopener noreferrer"`, 쿠팡 파트너스 채널 ID `33333333` 만 사용.
- 기존 티스토리(`kkshow.tistory.com`, `humornoid-1.tistory.com`, `info34165.tistory.com`)와 제목·검색 의도 중복 금지. 발행 전 RSS로 겹침을 확인합니다.
- 직접 써 보지 않은 제품을 써 본 것처럼 쓰지 않고, 확인하지 않은 가격·스펙·하중을 만들지 않습니다.

## 커스텀 도메인(`blog.ctrd.co.kr`) 연결 절차

1. Cloudflare DNS에 레코드 1개 추가:
   - 타입: `CNAME`
   - 이름: `blog`
   - 대상: `dbsdudwns3501.github.io`
   - 프록시 상태: **DNS only (주황 구름 OFF)**
2. DNS가 반영되면(보통 몇 분) 저장소의 `CNAME.pending` 을 `CNAME` 으로 이름을 바꿔 커밋합니다.
3. 기준 URL을 새 도메인으로 바꿔 다시 빌드합니다.

```bash
python3 scripts/build.py --base-url https://blog.ctrd.co.kr
git add -A && git commit -m "Set custom domain blog.ctrd.co.kr" && git push
```

4. GitHub 저장소 Settings → Pages 에서 커스텀 도메인이 `blog.ctrd.co.kr` 로 잡혔는지 확인하고 **Enforce HTTPS** 를 켭니다.

> `CNAME` 파일이 저장소에 있는 동안에는 GitHub Pages가 `https://dbsdudwns3501.github.io/oneroom-living-note/` 를 `https://blog.ctrd.co.kr/` 로 넘깁니다. DNS 연결 전에는 `CNAME` 을 올리지 않고 `CNAME.pending` 으로 두었습니다.
