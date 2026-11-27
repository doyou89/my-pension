"""삼성증권 화면 탐색기 — Functional Design 조사용 (조회 전용).

사용자가 직접 로그인한 Edge 창에 CDP 로 붙어서 화면 구조 (표 · 탭 · 버튼 · 본문) 를
읽어 out/ 에 저장한다. 이 도구는
  - 입력란에 아무것도 입력하지 않는다 (아이디 · 비밀번호 · 인증서 포함)
  - 주문 · 이체 · 신청 등 계좌를 바꿀 수 있는 버튼은 누르지 않는다 (guard)
  - 확인 창 (alert / confirm) 은 항상 닫기 (dismiss) 로 응답한다
  - samsungpop.com 밖으로 나가지 않는다
  - 계좌번호 · 주민번호 · 전화번호 · mask.txt 의 단어를 가려서 저장 · 출력한다
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
PROFILE = ROOT / "profile"
PORT = 9333
START_URL = "https://www.samsungpop.com/"
ALLOWED_HOST = re.compile(os.environ.get("SCREEN_EXPLORER_HOSTS", r"(^|\.)samsungpop\.com$"))

# ---------------------------------------------------------------- guard
# 항상 차단: 상태를 바꾸거나 세션을 끝낼 수 있는 동작
HARD_DENY = re.compile(
    "로그아웃|인증서|비밀번호|탈퇴|해지|삭제|취소|정정|신청|실행|확인|동의|제출|저장"
    "|등록|변경|가입|청약|개설|결제|전송|보내기|연장|재발급|발급|다운로드|인쇄|장바구니|담기|관심"
)
# 거래 화면: 읽기 화면임을 알리는 단어가 함께 있을 때만 허용
SOFT_DENY = re.compile(
    "주문|매수|매도|매매|이체|출금|입금|송금|납입|대출|인출|환전|운용지시|교체|전환|리밸런싱"
)
READ_HINT = re.compile("내역|현황|조회|안내|목록|잔고|검색|가능")
URL_DENY = re.compile(r"order|trade|transfer|withdraw|logout|cert", re.I)
SUBMIT_OK = re.compile("조회|검색")


# 실행 버튼으로 보이는 짧은 글자: --enter-trade 로도 풀리지 않음
EXEC_EXACT = re.compile(
    r"^(현금|신용|예약|일괄|전량|바로)?\s*(매수|매도|주문|매매|이체|출금|입금|납입|환전|교체|전환)(주문|하기|실행|접수)?$"
)


def guard(text, el_type="", enter_trade=False):
    """누르면 안 되는 이유를 돌려준다. 눌러도 되면 None.

    enter_trade: 사용자가 지시한 거래 메뉴 '진입' 용. 메뉴 · 화면 이름 (거래 화면) 만 풀고,
    변경성 동작과 실행 버튼은 그대로 막는다.
    """
    if HARD_DENY.search(text):
        return "차단: 변경성 동작"
    if EXEC_EXACT.search(text.strip()):
        return "차단: 거래 화면"
    if SOFT_DENY.search(text) and not READ_HINT.search(text) and not enter_trade:
        return "차단: 거래 화면"
    if el_type == "submit" and not SUBMIT_OK.search(text):
        return "차단: 제출 버튼"
    return None


# ---------------------------------------------------------------- masking
ACCOUNT_RE = re.compile(r"\d{8,12}-\d{2}")
_MASKS = [
    (
        re.compile(r"(?<!\d)\d{6}-[1-4]\d{6}(?!\d)"),
        "******-*******",
    ),  # 주민번호 (메뉴 코드 M+13자리와 겹치지 않게 - 필수)
    (re.compile(r"(?<![\d-])\d{8,12}-(\d{2})(?!\d)"), r"…-\1"),  # 계좌번호 → 끝 2자리
    (re.compile(r"(?<!\d)01\d-?\d{3,4}-?\d{4}(?!\d)"), "01*-****-****"),  # 전화
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "***@***"),  # 이메일
    (re.compile(r"(?<![\d,.])\d{10,12}(?![\d,.])"), "**********"),  # 긴 숫자열
]


def _mask_terms():
    f = ROOT / "mask.txt"
    if not f.exists():
        return []
    return [
        t.strip() for t in f.read_text(encoding="utf-8").splitlines() if t.strip() and not t.startswith("#")
    ]


MASK_TERMS = _mask_terms()


def mask(s):
    if not isinstance(s, str):
        return s
    for term in MASK_TERMS:
        s = s.replace(term, "〇〇〇")
    for pat, rep in _MASKS:
        s = pat.sub(rep, s)
    return s


def mask_deep(o):
    if isinstance(o, str):
        return mask(o)
    if isinstance(o, list):
        return [mask_deep(x) for x in o]
    if isinstance(o, dict):
        return {k: mask_deep(v) for k, v in o.items()}
    return o


# ---------------------------------------------------------------- in-page JS
JS_COMMON = r"""
const clean = s => (s || '').replace(/\s+/g, ' ').trim();
const vis = el => {
  const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
  return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
};
const txt = el => clean(el.innerText || el.value || el.getAttribute('title')
  || el.getAttribute('aria-label') || (el.querySelector('img[alt]') || {}).alt || '');
const SEL = 'a, button, [role=tab], [role=button], [role=menuitem], input[type=button], input[type=submit], input[type=image], [onclick], label';
const cands = (all) => [...document.querySelectorAll(SEL)]
  .filter(el => !el.querySelector(SEL))
  .filter(el => all || vis(el))
  .filter(el => { const t = txt(el); return t.length > 0 && t.length <= 40; });
"""

JS_CAPTURE = (
    "() => { const arg = __ARG__;"
    + JS_COMMON
    + r"""
  const isSel = el => el.getAttribute('aria-selected') === 'true'
    || /(^|\s)(on|active|selected|current)(\s|$)/.test(
         (el.className && el.className.baseVal === undefined ? el.className : '') + ' ' +
         (el.parentElement && typeof el.parentElement.className === 'string' ? el.parentElement.className : ''));
  const clickables = cands(arg.all).map(el => ({
    text: txt(el), tag: el.tagName.toLowerCase(), type: el.getAttribute('type') || '',
    role: el.getAttribute('role') || '',
    href: (el.getAttribute('href') || '').slice(0, 160),
    onclick: clean(el.getAttribute('onclick')).slice(0, 160),
    selected: isSel(el), hidden: !vis(el),
  }));
  const tables = [...document.querySelectorAll('table')]
    .filter(t => vis(t) && !t.querySelector('table'))
    .map(t => {
      const rows = [...t.rows].map(r => [...r.cells].map(c => clean(c.innerText)));
      return { caption: clean((t.caption && t.caption.innerText) || t.getAttribute('summary')),
               nrows: rows.length, rows: rows.slice(0, arg.maxRows) };
    }).filter(t => t.nrows > 0);
  const headings = [...document.querySelectorAll('h1,h2,h3,h4,[class*=tit]')]
    .filter(vis).map(txt).filter(t => t && t.length <= 60).slice(0, 40);
  const selects = [...document.querySelectorAll('select')].filter(vis).map(s => ({
    name: s.name || s.id || '', value: clean((s.selectedOptions[0] || {}).text),
    options: [...s.options].map(o => clean(o.text)).slice(0, 40) }));
  const inputs = {};
  [...document.querySelectorAll('input')].filter(vis)
    .forEach(i => { const t = i.type || 'text'; inputs[t] = (inputs[t] || 0) + 1; });
  return JSON.stringify({
    url: location.href, title: document.title, clickables, tables,
    headings: [...new Set(headings)], selects, inputs,
    canvases: [...document.querySelectorAll('canvas')].filter(vis).length,
    text: document.body ? document.body.innerText : '',
  });
}"""
)

JS_FIND = (
    "() => { const arg = __ARG__;"
    + JS_COMMON
    + r"""
  const list = cands(arg.all);
  let m = list.filter(el => txt(el) === arg.text);
  if (!m.length) m = list.filter(el => txt(el).includes(arg.text));
  return m[arg.nth] || null;
}"""
)

JS_DESCRIBE = (
    "(el) => {"
    + JS_COMMON
    + r"""
  return JSON.stringify({ text: txt(el), type: el.getAttribute('type') || '' });
}"""
)


def js(src, arg):
    return src.replace("__ARG__", json.dumps(arg, ensure_ascii=False))


# ---------------------------------------------------------------- browser
def find_browser():
    for p in [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]:
        if Path(p).exists():
            return p
    sys.exit("Edge / Chrome 을 찾지 못했습니다.")


def cdp_alive():
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/version", timeout=2)
        return True
    except Exception:
        return False


def host_ok(url):
    if url.startswith("about:"):
        return True
    return bool(ALLOWED_HOST.search(urlparse(url).hostname or ""))


class Session:
    """떠 있는 브라우저에 붙는다. 끝날 때 브라우저는 닫지 않는다."""

    def __init__(self, page_idx=None):
        if not cdp_alive():
            sys.exit("브라우저가 떠 있지 않습니다. 먼저 `explore start` 를 실행하세요.")
        from playwright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.connect_over_cdp(f"http://127.0.0.1:{PORT}")
        self.ctx = self.browser.contexts[0]
        self.ctx.on("page", self._watch)
        for p in self.ctx.pages:
            self._watch(p)
        self.page = self._pick(page_idx)

    def _watch(self, page):
        def on_dialog(d):
            print(f"[dialog 닫음] {d.type}: {mask(d.message)[:200]}")
            try:
                d.dismiss()
            except Exception:
                pass

        page.on("dialog", on_dialog)

    def _pick(self, idx):
        pages = [p for p in self.ctx.pages if not p.url.startswith("devtools:")]
        if not pages:
            sys.exit("열린 탭이 없습니다.")
        if idx is not None:
            return pages[idx]
        ok = [p for p in pages if host_ok(p.url) and not p.url.startswith("about:")]
        return (ok or pages)[-1]

    def close(self):
        self._pw.stop()  # 연결만 끊음


def settle(page, extra=0.8):
    try:
        page.wait_for_load_state("domcontentloaded", timeout=15000)
    except Exception:
        pass
    try:
        page.wait_for_load_state("networkidle", timeout=5000)
    except Exception:
        pass
    time.sleep(extra)


# ---------------------------------------------------------------- capture
def capture(page, all_links=False, max_rows=80):
    frames = []
    for i, fr in enumerate(page.frames):
        try:
            if not host_ok(fr.url):  # 보안 프로그램의 로컬 frame 등은 읽지 않음
                continue
            d = json.loads(fr.evaluate(js(JS_CAPTURE, {"all": all_links, "maxRows": max_rows})))
        except Exception as e:  # 떨어져 나간 frame · 접근 불가 frame
            d = {"url": fr.url, "error": str(e)[:120]}
        if not d.get("error") and not (d["text"] or "").strip() and not d["tables"]:
            continue
        d["frame"] = i
        for c in d.get("clickables", []):
            c["guard"] = guard(c["text"], c["type"])
        frames.append(d)
    return mask_deep({"url": page.url, "title": page.title(), "frames": frames})


def signature(data):
    parts = []
    for f in data["frames"]:
        parts.append(f.get("url", "").split("#")[0])
        parts += f.get("headings", [])[:10]
        parts += ["|".join(t["rows"][0]) for t in f.get("tables", [])]
        parts += [c["text"] for c in f.get("clickables", []) if c.get("selected")]
    return hashlib.sha1("\n".join(parts).encode("utf-8")).hexdigest()[:12]


def md_table(rows):
    w = max(len(r) for r in rows)
    esc = lambda c: c.replace("|", "\\|")
    out = []
    for i, r in enumerate(rows):
        r = r + [""] * (w - len(r))
        out.append("| " + " | ".join(esc(c) for c in r) + " |")
        if i == 0:
            out.append("|" + " --- |" * w)
    return "\n".join(out)


def render(data, full_text=True, max_rows=80, max_click=150):
    L = [f"# {data['title']}", f"- URL: {data['url']}"]
    for f in data["frames"]:
        L.append(f"\n## frame {f['frame']}: {f.get('url', '')}")
        if f.get("error"):
            L.append(f"(읽지 못함: {f['error']})")
            continue
        if f["headings"]:
            L.append("- 제목: " + " / ".join(f["headings"][:15]))
        sel = [c["text"] for c in f["clickables"] if c["selected"]]
        if sel:
            L.append("- 선택된 탭 · 메뉴: " + " / ".join(dict.fromkeys(sel)))
        if f["inputs"]:
            L.append(f"- 입력란: {f['inputs']}")
        if f["inputs"].get("password"):
            L.append("- ⚠️ 비밀번호 입력란이 있습니다 — 필요하면 사용자가 직접 입력 (도구는 입력하지 않음)")
        if f["canvases"]:
            L.append(f"- ⚠️ canvas {f['canvases']}개 — canvas 로 그린 표는 읽지 못함 (화면 캡처 참고)")
        for s in f["selects"]:
            L.append(f"- 선택 상자 {s['name']}: [{s['value']}] ← {' · '.join(s['options'])}")
        for n, t in enumerate(f["tables"]):
            L.append(f"\n### 표 {n + 1} ({t['nrows']}행) {t['caption']}")
            L.append(md_table(t["rows"][:max_rows]))
            if t["nrows"] > max_rows:
                L.append(f"… {t['nrows'] - max_rows}행 생략")
        if f["clickables"]:
            L.append("\n### 누를 수 있는 것")
            seen = {}
            for c in f["clickables"]:
                key = (c["text"], c["guard"], c["hidden"])
                seen[key] = seen.get(key, 0) + 1
            for (text, g, hidden), cnt in list(seen.items())[:max_click]:
                tag = " ⛔" + g if g else ""
                tag += " (숨김)" if hidden else ""
                tag += f" ×{cnt}" if cnt > 1 else ""
                L.append(f"- {text}{tag}")
            if len(seen) > max_click:
                L.append(f"… {len(seen) - max_click}개 생략")
        if full_text:
            L.append("\n### 본문 텍스트\n```\n" + re.sub(r"\n\s*\n+", "\n", f["text"]).strip() + "\n```")
    return "\n".join(L)


def save(page, data, name, shot=True, html=True):
    OUT.mkdir(exist_ok=True)
    n = len([d for d in OUT.iterdir() if d.is_dir()]) + 1
    slug = re.sub(r"[^\w가-힣-]+", "_", name).strip("_")[:50] or "snap"
    d = OUT / f"{n:03d}-{slug}"
    d.mkdir()
    (d / "page.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / "text.md").write_text(render(data), encoding="utf-8")
    if html:
        for i, fr in enumerate(page.frames):
            try:
                (d / f"frame-{i}.html").write_text(mask(fr.content()), encoding="utf-8")
            except Exception:
                pass
    if shot:
        locs = []
        for fr in page.frames:
            locs.append(fr.get_by_text(ACCOUNT_RE))
            locs += [fr.get_by_text(t) for t in MASK_TERMS]
        try:
            page.screenshot(path=str(d / "shot.png"), full_page=True, mask=locs, timeout=20000)
        except Exception:
            try:
                page.screenshot(path=str(d / "shot.png"), mask=locs, timeout=20000)
            except Exception as e:
                print(f"[화면 캡처 실패] {str(e)[:100]}")
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(OUT / "index.md", "a", encoding="utf-8") as fp:
        fp.write(f"- {stamp} [{d.name}]({d.name}/text.md) — {data['title']} — {data['url']}\n")
    return d


def snap(s, name, args, quiet=False):
    data = capture(s.page, all_links=getattr(args, "all", False), max_rows=args.max_rows)
    d = save(s.page, data, name, shot=not args.no_shot, html=not args.no_html)
    if not quiet:
        print(render(data, full_text=getattr(args, "text", False), max_rows=25, max_click=80))
    print(f"\n[저장] {d}")
    return data


# ---------------------------------------------------------------- actions
def find(page, text, nth=0, frame=None, all_=False):
    for i, fr in enumerate(page.frames):
        if frame is not None and i != frame:
            continue
        try:
            el = fr.evaluate_handle(js(JS_FIND, {"text": text, "nth": nth, "all": all_})).as_element()
        except Exception:
            continue
        if el:
            return el
    return None


def do_click(s, text, nth=0, frame=None, hover=False, enter_trade=False):
    """guard 를 통과한 요소만 누른다. (성공 여부, 새로 열린 탭 목록) 을 돌려준다."""
    el = find(s.page, text, nth, frame)
    if not el:
        print(f"[못 찾음] '{text}' (nth={nth})")
        return False, []
    info = json.loads(el.evaluate(JS_DESCRIBE))
    why = guard(info["text"], info["type"], enter_trade)
    if why and not hover:
        print(f"[{why}] '{mask(info['text'])}' — 누르지 않음")
        return False, []
    before = list(s.ctx.pages)
    prev_url = s.page.url
    try:
        el.scroll_into_view_if_needed(timeout=5000)
        el.hover(timeout=5000) if hover else el.click(timeout=8000)
    except Exception as e:
        print(f"[실패] '{mask(info['text'])}': {str(e).splitlines()[0][:120]}")
        return False, []
    settle(s.page)
    new = [p for p in s.ctx.pages if p not in before]
    for p in new:
        settle(p)
        if not host_ok(p.url):
            print(f"[외부 사이트 탭 닫음] {p.url[:100]}")
            p.close()
    new = [p for p in new if not p.is_closed()]
    if not host_ok(s.page.url):
        print(f"[외부 사이트로 이동 → 되돌아감] {s.page.url[:100]}")
        s.page.goto(prev_url)
        settle(s.page)
        return False, new
    return True, new


def safe_goto(s, url):
    if not host_ok(url):
        sys.exit(f"[차단] samsungpop.com 밖의 주소: {url}")
    if URL_DENY.search(urlparse(url).path + "?" + urlparse(url).query):
        sys.exit(f"[차단] 거래 · 인증 화면으로 보이는 주소: {url}")
    s.page.goto(url, wait_until="domcontentloaded")
    settle(s.page)


# ---------------------------------------------------------------- commands
def cmd_start(args):
    if cdp_alive():
        print(f"이미 떠 있습니다 (포트 {PORT}). 로그인 후 `explore snap` 을 실행하세요.")
        return
    cmd = [
        find_browser(),
        f"--remote-debugging-port={PORT}",
        "--remote-debugging-address=127.0.0.1",
        f"--user-data-dir={PROFILE}",
        "--no-first-run",
        "--no-default-browser-check",
    ]
    if args.headless:
        cmd.append("--headless=new")
    cmd.append(args.url)
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(cmd, creationflags=flags, close_fds=True)
    for _ in range(40):
        if cdp_alive():
            break
        time.sleep(0.5)
    else:
        sys.exit("브라우저를 띄우지 못했습니다.")
    print(
        "브라우저를 열었습니다.\n"
        "1) 열린 창에서 삼성증권에 직접 로그인하세요 (도구는 로그인 정보를 다루지 않습니다)\n"
        "2) 로그인이 끝나면 Claude 에게 알리거나 `explore snap` / `explore crawl` 을 실행하세요"
    )


def cmd_stop(args):
    s = Session()
    try:
        s.browser.new_browser_cdp_session().send("Browser.close")
    except Exception:
        pass
    print("브라우저를 닫았습니다.")


def cmd_pages(args):
    s = Session()
    pages = [p for p in s.ctx.pages if not p.url.startswith("devtools:")]
    for i, p in enumerate(pages):
        cur = "→" if p == s.page else " "
        print(f"{cur} {i}: {mask(p.title())[:40]} — {mask(p.url)[:120]}")
    s.close()


def cmd_snap(args):
    s = Session(args.page)
    snap(s, args.name or s.page.title() or "snap", args)
    s.close()


def cmd_click(args):
    s = Session(args.page)
    ok, new = do_click(
        s, args.text, args.nth, args.frame, hover=args.cmd == "hover", enter_trade=args.enter_trade
    )
    if ok:
        if new:
            print(f"[새 탭 {len(new)}개 열림 → 마지막 탭을 읽음]")
            s.page = new[-1]
        snap(s, args.name or f"{args.cmd}-{args.text}", args)
    s.close()
    sys.exit(0 if ok else 2)


def cmd_goto(args):
    s = Session(args.page)
    safe_goto(s, args.url)
    snap(s, args.name or "goto", args)
    s.close()


JS_SCROLL = r"""() => {
  let n = 0;
  for (const el of document.querySelectorAll('div, tbody, ul, section')) {
    const s = getComputedStyle(el);
    if (/(auto|scroll)/.test(s.overflowY) && el.scrollHeight > el.clientHeight + 5) {
      el.scrollTop = el.scrollHeight; el.dispatchEvent(new Event('scroll', {bubbles: true})); n++;
    }
  }
  window.scrollTo(0, document.documentElement.scrollHeight);
  return String(n);
}"""


def cmd_scroll(args):
    """목록이 스크롤로 더 불러와지는 화면에서 끝까지 내린다 (읽기 동작)."""
    s = Session(args.page)
    for _ in range(args.times):
        for fr in s.page.frames:
            if host_ok(fr.url):
                try:
                    fr.evaluate(JS_SCROLL)
                except Exception:
                    pass
        time.sleep(args.wait)
    snap(s, args.name or "scroll", args, quiet=args.quiet)
    s.close()


def cmd_back(args):
    s = Session(args.page)
    s.page.go_back()
    settle(s.page)
    snap(s, args.name or "back", args)
    s.close()


def cmd_crawl(args):
    """현재 화면에서 시작해 키워드에 맞는 탭 · 메뉴 · 버튼을 차례로 눌러 보며 저장한다."""
    s = Session(args.page)
    kw = re.compile(args.keywords)
    start = s.page.url
    queue, seen, tried, saved = [[]], set(), set(), 0
    t0 = time.time()
    while queue and saved < args.max_pages and time.time() - t0 < args.max_seconds:
        path = queue.pop(0)
        label = " > ".join(t for t, _ in path) or "(시작 화면)"
        target, opened = s.page, []
        if path:
            try:
                s.page.goto(start, wait_until="domcontentloaded")
                settle(s.page)
            except Exception as e:
                print(f"[시작 화면 복귀 실패] {str(e)[:100]}")
                break
            ok = True
            for text, nth in path:
                ok, opened = do_click(s, text, nth)
                if not ok:
                    break
                if opened:  # 새 탭 · 팝업이 열리면 그 안에서 이어감
                    s.page = opened[-1]
            if not ok:
                s.page = target
                continue
        data = capture(s.page)
        sig = signature(data)
        if sig in seen:
            print(f"[같은 화면] {label}")
        else:
            seen.add(sig)
            d = save(
                s.page,
                data,
                "crawl-" + "-".join(t for t, _ in path) if path else "crawl-start",
                shot=not args.no_shot,
                html=not args.no_html,
            )
            saved += 1
            ntab = sum(len(f.get("tables", [])) for f in data["frames"])
            print(f"[{saved}] {label} — 표 {ntab}개 → {d.name}")
            if len(path) < args.depth:
                for f in data["frames"]:
                    for c in f.get("clickables", []):
                        t = c["text"]
                        if c["guard"] or c["hidden"] or t in tried or not kw.search(t):
                            continue
                        tried.add(t)
                        queue.append(path + [(t, 0)])
        if s.page != target:  # 이 도구가 연 탭만 닫음
            for p in opened:
                if p != target and not p.is_closed():
                    p.close()
            s.page = target
    try:
        s.page.goto(start, wait_until="domcontentloaded")
    except Exception:
        pass
    print(f"\n완료: {saved}개 화면 저장, 남은 후보 {len(queue)}개. 목록: {OUT / 'index.md'}")
    s.close()


DEFAULT_KW = (
    "퇴직연금|연금|DC|IRP|잔고|보유|자산|평가|수익률|예수금|현금|상품현황|종목"
    "|국내주식|해외주식|채권|단기상품|펀드|ETF|전체|매수가능|상세|더보기"
)


def main():
    for st in (sys.stdout, sys.stderr):
        st.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="explore", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--page", type=int, help="탭 번호 (`pages` 참고). 기본: 마지막 삼성증권 탭")
        p.add_argument("--name", help="저장 폴더 이름")
        p.add_argument("--all", action="store_true", help="숨은 메뉴 링크도 목록에 포함")
        p.add_argument("--text", action="store_true", help="본문 텍스트도 출력")
        p.add_argument("--no-shot", action="store_true", help="화면 캡처 안 함")
        p.add_argument("--no-html", action="store_true", help="HTML 저장 안 함")
        p.add_argument("--max-rows", type=int, default=80, help="표 하나에서 저장할 최대 행 수")
        return p

    p = sub.add_parser("start", help="브라우저 열기 (로그인은 사용자가 직접)")
    p.add_argument("--url", default=START_URL)
    p.add_argument("--headless", action="store_true", help=argparse.SUPPRESS)
    p.set_defaults(fn=cmd_start)
    sub.add_parser("stop", help="브라우저 닫기").set_defaults(fn=cmd_stop)
    sub.add_parser("pages", help="열린 탭 목록").set_defaults(fn=cmd_pages)
    common(sub.add_parser("snap", help="현재 화면 읽어 저장")).set_defaults(fn=cmd_snap)
    for name, h in (
        ("click", "글자로 찾아 누르고 결과 화면 저장"),
        ("hover", "마우스를 올려 숨은 메뉴 펼치기"),
    ):
        p = common(sub.add_parser(name, help=h))
        p.add_argument("text")
        p.add_argument("--nth", type=int, default=0, help="같은 글자가 여러 개일 때 순번 (0부터)")
        p.add_argument("--frame", type=int, help="frame 번호")
        p.add_argument(
            "--enter-trade",
            action="store_true",
            help="사용자가 지시한 거래 메뉴 진입만 허용 (실행 버튼 · 변경성 동작은 계속 차단)",
        )
        p.set_defaults(fn=cmd_click)
    p = common(sub.add_parser("goto", help="주소로 이동 (samsungpop.com 만)"))
    p.add_argument("url")
    p.set_defaults(fn=cmd_goto)
    common(sub.add_parser("back", help="뒤로 가기")).set_defaults(fn=cmd_back)
    p = common(sub.add_parser("scroll", help="스크롤을 끝까지 내려 목록을 더 불러옴"))
    p.add_argument("--times", type=int, default=1)
    p.add_argument("--wait", type=float, default=1.2)
    p.add_argument("--quiet", action="store_true")
    p.set_defaults(fn=cmd_scroll)
    p = common(sub.add_parser("crawl", help="현재 화면부터 자동 탐색"))
    p.add_argument("--keywords", default=DEFAULT_KW, help="누를 대상 글자 (정규식)")
    p.add_argument("--depth", type=int, default=2)
    p.add_argument("--max-pages", type=int, default=25)
    p.add_argument("--max-seconds", type=int, default=600)
    p.set_defaults(fn=cmd_crawl)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
