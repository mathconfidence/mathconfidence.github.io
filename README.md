# 에이드 수학 공부방 공식 홈페이지

용인 양지읍 **에이드 수학 공부방**의 공개 홈페이지입니다.
<https://lovesky974666-ai.github.io/>

- 위치: 경기도 용인시 처인구 양지읍 남곡로 38-8 라온제나 204호 (용동중학교 옆)
- 상담: 0507-1337-3256 (네이버 안심번호) · 정기휴무 화·목
- 블로그: <https://blog.naver.com/mathwithconfidence>

## 이 저장소가 하는 일

1. **공부방 소개 페이지** — 학습 방식·후기·손풀이 사진·오시는 길·자주 묻는 질문.
2. **블로그 글 아카이브** — 네이버 블로그에 올라온 글을 이 페이지에도 함께 쌓습니다.
   하루 두 번(10:15·15:15 KST) 새 글을 확인해 더합니다.
3. **검색엔진·AI 검색 최적화** — JSON-LD(`LocalBusiness`·`EducationalOrganization`·`FAQPage`·`ItemList`),
   `robots.txt`, `sitemap.xml`, Open Graph/Twitter 카드, `canonical` 링크.

## 구조

```
index.html                      빌드 결과(직접 고치지 말 것 — build.py가 다시 만든다)
sitemap.xml                     빌드 결과
data/posts.json                 블로그 글 누적 저장소(빌드 결과이자 다음 빌드의 입력)
scripts/build.py                RSS → posts.json 병합 → index.html·sitemap.xml 렌더링
templates/index.template.html   페이지 본문 템플릿(문구·구조를 고칠 때는 이 파일)
assets/style.css                디자인(코발트 블루 + 크림 모눈 노트, 다크 모드 대응)
assets/app.js                   검색·주제 필터·더 보기·상세 패널 동작
images/                         로고·손풀이 사진·공유용 카드 이미지
robots.txt                      검색엔진·AI 크롤러 허용 + 사이트맵 위치
docs/github-actions-sync-blog.yml  GitHub Actions용 동기화 워크플로우(아래 설명 참고)
```

## 자동 동기화는 두 가지 경로로 돈다

- **기본(지금 도는 것): Pickle 정기 작업** — 하루 두 번(10:15·15:15 KST) `scripts/build.py`를 돌려
  새 글을 병합하고 이 저장소에 커밋·푸시합니다. GitHub 워크플로우 파일을 올릴 권한이 없어도 동작하며,
  푸시할 브랜치는 저장소 기본 브랜치(`root`)를 따라갑니다.
- **선택: GitHub Actions** — `docs/github-actions-sync-blog.yml` 내용을 웹 편집기에서
  `.github/workflows/sync-blog.yml`로 옮겨 넣으면 GitHub 쪽에서도 같은 동기화가 돕니다
  (`workflow_dispatch` + `cron: '15 1,6 * * *'`). 두 경로가 함께 돌아도 결과는 같고,
  바뀐 내용이 없으면 커밋하지 않습니다.

## 글 누적 방식

네이버 블로그 RSS는 **최근 50편만** 돌려줍니다. 그래서 `scripts/build.py`는
RSS에서 받은 글을 `data/posts.json`에 **기존 글과 병합해 제한 없이 누적**합니다.
`data/posts.json`이 곧 1~2년치 아카이브이므로 **지우지 마세요**.
RSS 조회가 실패한 날은 저장된 글로 페이지만 다시 만들어 집니다(글이 사라지지 않음).

## 저장소 이름과 공개 주소

공개 주소가 `https://lovesky974666-ai.github.io/`(루트)가 되려면 이 저장소의 이름이
**`lovesky974666-ai.github.io`** 여야 합니다. 다른 이름(예: `-`)이면 주소가 `https://lovesky974666-ai.github.io/<저장소이름>/`이 됩니다.
GitHub에서 `Settings → Repository name`으로 이름을 바꾸면 그대로 루트 주소가 됩니다.

홈페이지 공개는 `Settings → Pages`에서 **Source: Deploy from a branch → `root` / `/`** 로 설정되어 있습니다(배포 브랜치는 저장소 기본 브랜치 `root`).

## 문구·정보를 고칠 때

- 확인되지 않은 정보는 넣지 않습니다: **영업시간 시각, 수강료, 합격 실적, 학생 수**.
  정기휴무는 **화·목**입니다.
- 학생 얼굴이 나온 사진은 쓰지 않습니다(초상권).
- 문구는 `templates/index.template.html`에서 고치고 `python3 scripts/build.py`로 다시 만듭니다.
- JSON-LD·`robots.txt`의 주소는 `https://lovesky974666-ai.github.io/` 기준입니다.

## 직접 빌드하기

```bash
python3 scripts/build.py     # 표준 라이브러리만 사용(설치할 패키지 없음)
```
