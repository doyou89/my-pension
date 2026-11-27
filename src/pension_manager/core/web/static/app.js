// pension_manager 화면 보조 스크립트 (서버 검증이 최종, 이 스크립트는 편의 기능만)
(function () {
  "use strict";
  var OVERRIDE_KINDS = ["채권", "예금"];

  // 직접 입력: 종류가 ETF · 주식이면 평가금액 · 매입금액 칸을 읽기 전용으로 (BR-IN-11 안내).
  // disabled 를 쓰면 칸이 전송되지 않아 행별 값의 줄이 어긋나므로 readOnly 사용
  function syncOverride(select) {
    var row = select.closest("tr");
    if (!row) return;
    var allowed = OVERRIDE_KINDS.indexOf(select.value) >= 0 || select.value === "";
    row.querySelectorAll(".override-input").forEach(function (input) {
      input.readOnly = !allowed;
      if (!allowed) input.value = "";
    });
  }

  // 종목 분류: 자산군을 바꾸면 위험 · 안전을 그 자산군의 기본값으로 (BR-CL-10)
  function syncRisk(select) {
    var option = select.options[select.selectedIndex];
    var row = select.closest("tr");
    var risk = row && row.querySelector(".risk-select");
    if (option && risk && option.dataset.defaultRisk) risk.value = option.dataset.defaultRisk;
  }

  document.addEventListener("change", function (event) {
    var t = event.target;
    if (t.classList.contains("kind-select")) syncOverride(t);
    if (t.classList.contains("class-select")) syncRisk(t);
  });

  document.addEventListener("click", function (event) {
    var btn = event.target.closest(".remove-row");
    if (!btn) return;
    var row = btn.closest("tr");
    if (row && document.querySelectorAll("#holding-rows tr").length > 1) row.remove();
  });

  function init(root) {
    (root || document).querySelectorAll(".kind-select").forEach(syncOverride);
  }

  // 작업 상태 조각이 "끝남" 으로 바뀌면 결과 화면으로 이동 (data-auto-redirect, 예: 추천 결과)
  document.addEventListener("htmx:afterSettle", function () {
    var done = document.querySelector("[data-auto-redirect]");
    if (done) window.location.assign(done.getAttribute("data-auto-redirect"));
  });
  document.addEventListener("DOMContentLoaded", function () { init(document); });
  document.addEventListener("htmx:afterSwap", function (event) { init(event.target); });
})();
