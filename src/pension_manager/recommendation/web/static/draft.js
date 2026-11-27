// 목표 포트폴리오 편집 화면 보조 (서버 검사가 최종, BR-TP-02 · 03 · 08)
(function () {
  "use strict";
  var dirty = false;

  function form() { return document.getElementById("draft-form"); }
  function changed() {
    dirty = true;
    var f = form();
    if (f && window.htmx) window.htmx.trigger(f, "draft-changed");
  }

  // 줄 삭제
  document.addEventListener("click", function (event) {
    var btn = event.target.closest("[data-remove-draft-row]");
    if (!btn) return;
    var row = btn.closest("tr");
    if (row) row.remove();
    changed();
  });

  // 이미 있는 종목을 다시 추가하면 추가하지 않고 그 줄로 이동 (BR-TP-02)
  document.addEventListener("htmx:beforeRequest", function (event) {
    var btn = event.target.closest && event.target.closest("[data-add-code]");
    if (!btn) return;
    var code = btn.getAttribute("data-add-code");
    var rows = document.querySelectorAll("#draft-rows tr[data-code]");
    for (var i = 0; i < rows.length; i++) {
      if (rows[i].getAttribute("data-code") === code) {
        event.preventDefault();
        var input = rows[i].querySelector("input[name=weight]");
        if (input) input.focus();
        return;
      }
    }
  });
  document.addEventListener("htmx:afterSwap", function (event) {
    if (event.target && event.target.id === "draft-rows") changed();
  });

  document.addEventListener("input", function (event) {
    if (event.target.closest("#draft-form") && event.target.name !== "q") dirty = true;
  });

  // 확정하지 않고 떠나면 확인 창 (BR-TP-08)
  document.addEventListener("submit", function () { dirty = false; });
  window.addEventListener("beforeunload", function (event) {
    if (dirty && form()) {
      event.preventDefault();
      event.returnValue = "확정하지 않은 내용은 사라집니다";
    }
  });
})();
