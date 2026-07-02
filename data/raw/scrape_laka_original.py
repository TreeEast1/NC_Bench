#!/usr/bin/env python3
"""抓取 laka.org 欧洲 INES 事件报告，整理为 Markdown 文件。"""
import os
import re
import time
import html
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = "https://www.laka.org"
LIST_URL = "https://www.laka.org/docu/ines/location/europe/"
OUT_DIR = "/Users/licochen/Desktop/NC_Bench/laka_europe_reports"
TOTAL_PAGES = 21
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh) AppleWebKit/537.36"}

os.makedirs(OUT_DIR, exist_ok=True)


def fetch(url, retries=3):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:
            if i == retries - 1:
                raise
            time.sleep(2)


def parse_list_page(html_text):
    """提取每行：date, ines, title, event_id, location"""
    # 找到主表格区域
    rows = re.findall(r"<tr><td>(\d{2}-\d{2}-\d{4})</td>(.*?)</tr>", html_text, re.S)
    items = []
    for date, rest in rows:
        # INES level
        ines_m = re.search(r'/docu/ines/level/(\d*)"[^>]*>([^<]*)</a>', rest)
        ines = re.sub(r"&nbsp;", " ", ines_m.group(2)).strip() if ines_m else ""
        # event id + title
        ev_m = re.search(r'/docu/ines/event/(\d+)">([^<]+)</a>', rest)
        if not ev_m:
            continue
        eid = ev_m.group(1)
        title = html.unescape(ev_m.group(2)).strip()
        # location: 最后一个 td
        loc_m = re.search(r"<td>([^<]+)</td>\s*$", rest)
        location = html.unescape(loc_m.group(1)).strip() if loc_m else ""
        items.append({
            "date": date,
            "ines": ines,
            "event_id": eid,
            "title": title,
            "location": location,
        })
    return items


def strip_tags(s):
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"</?(?:strong|em|u|span|p|div|a|fieldset)[^>]*>", "", s)
    s = re.sub(r"<[^>]+>", "", s)
    return html.unescape(s).strip()


def parse_event_page(html_text, item):
    """提取事件描述 + Nuclear event report 段。"""
    result = dict(item)

    # 主描述：在 fieldset 之前一般有 <p> 段
    # 找标题后 主描述
    desc_m = re.search(
        r'<h[12][^>]*>.*?</h[12]>(.*?)<fieldset>', html_text, re.S
    )
    main_desc = ""
    if desc_m:
        chunk = desc_m.group(1)
        # 抽取所有 p
        ps = re.findall(r"<p[^>]*>(.*?)</p>", chunk, re.S)
        main_desc = "\n\n".join(strip_tags(p) for p in ps if strip_tags(p))

    # Location / Event date 行
    loc_m = re.search(r"<strong>Location:</strong>\s*([^<\n]+)", html_text)
    edate_m = re.search(r"<strong>Event date:</strong>\s*([^<\n]+)", html_text)

    # Nuclear event report 块
    rep_m = re.search(
        r'<div id="event_report"[^>]*>(.*?)</div>', html_text, re.S
    )
    report_md = ""
    if rep_m:
        block = rep_m.group(1)
        # 移除前置说明 p
        block = re.sub(r'<p[^>]*>.*?</p>', '', block, count=1, flags=re.S)
        # 替换 <strong>X:</strong> 为 **X:**, <br> 为换行
        block = re.sub(r"<strong>([^<]+)</strong>", r"**\1**", block)
        block = re.sub(r"<br\s*/?>", "\n", block)
        block = re.sub(r"<[^>]+>", "", block)
        report_md = html.unescape(block).strip()

    result["main_description"] = main_desc
    result["location_full"] = strip_tags(loc_m.group(1)) if loc_m else item.get("location", "")
    result["event_date"] = strip_tags(edate_m.group(1)) if edate_m else item.get("date", "")
    result["nuclear_event_report"] = report_md
    return result


def safe_filename(s, maxlen=120):
    s = re.sub(r"[\\/:*?\"<>|\n\r\t]", "_", s)
    s = re.sub(r"\s+", " ", s).strip().strip(".")
    return s[:maxlen]


def write_markdown(item):
    fname = f"{item['event_id']}_{safe_filename(item['title'])}.md"
    path = os.path.join(OUT_DIR, fname)
    lines = [
        f"# {item['title']}",
        "",
        f"- **Event ID:** {item['event_id']}",
        f"- **Event date:** {item.get('event_date','')}",
        f"- **INES rating:** {item.get('ines','')}",
        f"- **Location:** {item.get('location_full','')}",
        f"- **Source URL:** {BASE}/docu/ines/event/{item['event_id']}",
        "",
        "## Description",
        "",
        item.get("main_description", "") or "_(no description)_",
        "",
        "## Nuclear event report",
        "",
        item.get("nuclear_event_report", "") or "_(no ERF report on page)_",
        "",
    ]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path


def crawl_one(item):
    url = f"{BASE}/docu/ines/event/{item['event_id']}"
    try:
        h = fetch(url)
        full = parse_event_page(h, item)
        path = write_markdown(full)
        return (item["event_id"], item["title"], path, None)
    except Exception as e:
        return (item["event_id"], item["title"], None, str(e))


def main():
    all_items = []
    seen = set()
    for page in range(1, TOTAL_PAGES + 1):
        url = LIST_URL if page == 1 else f"{LIST_URL}?page={page}"
        print(f"[list] page {page}/{TOTAL_PAGES} {url}")
        h = fetch(url)
        items = parse_list_page(h)
        print(f"  -> {len(items)} rows")
        for it in items:
            if it["event_id"] not in seen:
                seen.add(it["event_id"])
                all_items.append(it)
        time.sleep(0.3)

    print(f"\nTotal unique events: {len(all_items)}")

    # index
    with open(os.path.join(OUT_DIR, "_INDEX.md"), "w", encoding="utf-8") as f:
        f.write("# LAKA INES Europe — Event Index\n\n")
        f.write(f"Total events: {len(all_items)}\n\n")
        f.write("| Date | INES | Title | Location | File |\n|---|---|---|---|---|\n")
        for it in all_items:
            fn = f"{it['event_id']}_{safe_filename(it['title'])}.md"
            f.write(
                f"| {it['date']} | {it['ines']} | {it['title']} | {it['location']} | [{fn}]({fn}) |\n"
            )

    ok = fail = 0
    failures = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(crawl_one, it) for it in all_items]
        for i, fu in enumerate(as_completed(futs), 1):
            eid, title, path, err = fu.result()
            if err:
                fail += 1
                failures.append((eid, title, err))
                print(f"  [{i}/{len(all_items)}] FAIL {eid} {title}: {err}")
            else:
                ok += 1
                if i % 25 == 0 or i == len(all_items):
                    print(f"  [{i}/{len(all_items)}] OK {eid}")

    print(f"\nDone. OK={ok}, FAIL={fail}")
    if failures:
        print("Failures:")
        for f in failures:
            print(" ", f)


if __name__ == "__main__":
    main()
