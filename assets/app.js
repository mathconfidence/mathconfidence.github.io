/* 에이드 수학 공부방 공개 홈페이지 — 화면 동작
   글 목록은 build.py가 정적 HTML로 미리 그려 둔다(JS를 실행하지 않는 크롤러도 읽을 수 있게).
   이 스크립트는 그 위에 검색·주제 필터·더 보기·상세 패널만 얹는다. */
(function () {
  "use strict";

  var PAGE_SIZE = 12;

  var list = document.getElementById("post-list");
  if (!list) return;

  var cards = Array.prototype.slice.call(list.querySelectorAll("article.post"));
  var els = {
    metaCount: document.getElementById("meta-count"),
    search: document.getElementById("search-input"),
    clear: document.getElementById("search-clear"),
    chips: document.getElementById("topic-chips"),
    listCount: document.getElementById("list-count"),
    moreWrap: document.getElementById("more-wrap"),
    moreBtn: document.getElementById("more-btn"),
    overlay: document.getElementById("post-overlay"),
    sheet: document.getElementById("post-sheet"),
    sheetDate: document.getElementById("sheet-date"),
    sheetCat: document.getElementById("sheet-cat"),
    sheetTitle: document.getElementById("sheet-title"),
    sheetTopics: document.getElementById("sheet-topics"),
    sheetSummary: document.getElementById("sheet-summary"),
    sheetTags: document.getElementById("sheet-tags"),
    sheetLink: document.getElementById("sheet-link"),
    sheetClose: document.getElementById("sheet-close"),
    imgOverlay: document.getElementById("img-overlay"),
    imgLarge: document.getElementById("img-large"),
    imgCap: document.getElementById("img-cap"),
    imgClose: document.getElementById("img-close")
  };

  var TOPIC_LABELS = { exam: "시험 대비", habit: "오답/습관", elem: "초등/예비중" };
  var state = { topic: "all", query: "", visible: PAGE_SIZE };
  var lastFocused = null;
  var cardById = {};
  cards.forEach(function (card) { cardById[card.getAttribute("data-id")] = card; });

  function topicsOf(card) {
    return (card.getAttribute("data-topics") || "").split(/\s+/).filter(Boolean);
  }

  function matches(card) {
    if (state.topic !== "all" && topicsOf(card).indexOf(state.topic) === -1) return false;
    var q = state.query.trim().toLowerCase();
    if (!q) return true;
    var hay = (card.getAttribute("data-search") || "").toLowerCase();
    return q.split(/\s+/).every(function (w) { return hay.indexOf(w) !== -1; });
  }

  function apply() {
    cards.forEach(function (card) { card.hidden = true; });
    var matched = cards.filter(matches);
    matched.slice(0, state.visible).forEach(function (card) { card.hidden = false; });

    var filtering = state.topic !== "all" || state.query.trim().length > 0;
    if (!cards.length) {
      els.listCount.textContent = "아직 올라온 글이 없습니다.";
    } else if (filtering) {
      els.listCount.textContent = "조건에 맞는 글 " + matched.length + "편 · " +
        Math.min(state.visible, matched.length) + "편 표시";
    } else {
      els.listCount.textContent = "전체 " + matched.length + "편 · " +
        Math.min(state.visible, matched.length) + "편 표시";
    }

    var hasMore = matched.length > state.visible;
    els.moreWrap.hidden = !hasMore;
    if (hasMore) els.moreBtn.textContent = "더 보기 (" + (matched.length - state.visible) + "편)";
  }

  function syncLock() {
    var anyOpen = !els.overlay.hidden || !els.imgOverlay.hidden;
    document.body.classList.toggle("lock", anyOpen);
  }

  function openPost(id) {
    var card = cardById[id];
    if (!card) return;
    lastFocused = document.activeElement;

    var topics = topicsOf(card);
    var tags = (card.getAttribute("data-tags") || "").split("|").filter(Boolean);
    var time = card.getAttribute("data-time") || "";

    els.sheetTitle.textContent = card.getAttribute("data-title") || "";
    els.sheetDate.textContent = (card.getAttribute("data-date") || "") + (time ? " " + time : "");
    var timeEl = card.querySelector("time");
    els.sheetDate.setAttribute("datetime", timeEl ? (timeEl.getAttribute("datetime") || "") : "");
    els.sheetCat.textContent = card.getAttribute("data-cat") || "블로그";
    els.sheetSummary.textContent =
      (card.querySelector(".post-summary") || {}).textContent || "요약이 없습니다. 원문에서 확인해 주세요.";
    els.sheetTopics.innerHTML = topics.map(function (k) {
      return '<span class="topic-badge topic-' + k + '">' + (TOPIC_LABELS[k] || k) + "</span>";
    }).join("");
    els.sheetTags.innerHTML = tags.length
      ? tags.map(function (t) { return "<li>#" + t + "</li>"; }).join("")
      : "<li>태그 없음</li>";

    var link = card.getAttribute("data-link") || "";
    if (link) {
      els.sheetLink.href = link;
      els.sheetLink.hidden = false;
    } else {
      els.sheetLink.hidden = true;
      els.sheetLink.removeAttribute("href");
    }

    els.overlay.hidden = false;
    els.sheet.scrollTop = 0;
    syncLock();
    els.sheetClose.focus();
  }

  function closePost() {
    if (els.overlay.hidden) return;
    els.overlay.hidden = true;
    syncLock();
    if (lastFocused && typeof lastFocused.focus === "function") lastFocused.focus();
  }

  function openImage(btn) {
    lastFocused = document.activeElement;
    els.imgLarge.src = btn.getAttribute("data-full") || "";
    els.imgLarge.alt = btn.getAttribute("data-alt") || "";
    els.imgCap.textContent = btn.getAttribute("data-cap") || "";
    els.imgOverlay.hidden = false;
    syncLock();
    els.imgClose.focus();
  }

  function closeImage() {
    if (els.imgOverlay.hidden) return;
    els.imgOverlay.hidden = true;
    syncLock();
    if (lastFocused && typeof lastFocused.focus === "function") lastFocused.focus();
  }

  list.addEventListener("click", function (e) {
    var btn = e.target.closest ? e.target.closest("[data-open]") : null;
    if (btn) openPost(btn.getAttribute("data-open"));
  });

  els.chips.addEventListener("click", function (e) {
    var btn = e.target.closest ? e.target.closest(".chip") : null;
    if (!btn) return;
    state.topic = btn.getAttribute("data-topic");
    state.visible = PAGE_SIZE;
    Array.prototype.forEach.call(els.chips.querySelectorAll(".chip"), function (chip) {
      chip.setAttribute("aria-pressed", chip === btn ? "true" : "false");
    });
    apply();
  });

  els.search.addEventListener("input", function () {
    state.query = els.search.value;
    state.visible = PAGE_SIZE;
    els.clear.hidden = state.query.length === 0;
    apply();
  });

  els.clear.addEventListener("click", function () {
    els.search.value = "";
    state.query = "";
    state.visible = PAGE_SIZE;
    els.clear.hidden = true;
    apply();
    els.search.focus();
  });

  els.moreBtn.addEventListener("click", function () {
    state.visible += PAGE_SIZE;
    apply();
  });

  els.sheetClose.addEventListener("click", closePost);
  els.imgClose.addEventListener("click", closeImage);

  els.overlay.addEventListener("click", function (e) {
    if (e.target === els.overlay) closePost();
  });
  els.imgOverlay.addEventListener("click", function (e) {
    if (e.target === els.imgOverlay) closeImage();
  });

  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    if (!els.imgOverlay.hidden) { closeImage(); return; }
    if (!els.overlay.hidden) closePost();
  });

  Array.prototype.forEach.call(document.querySelectorAll(".shot-btn"), function (btn) {
    btn.addEventListener("click", function () { openImage(btn); });
  });

  /* 처음 보여 줄 12편만 남기고 접는다. (JS가 없으면 전체 글이 그대로 보인다) */
  apply();
})();
