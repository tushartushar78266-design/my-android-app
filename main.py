import asyncio
import inspect
import re

import flet as ft
import httpx

from bd_data import BD_BANGLADESH_DATA

# =====================================================================
#  কনফিগ: Supabase প্রজেক্ট তৈরি করে এই দুটো মান বসান (README দেখুন)
# =====================================================================
SUPABASE_URL = "https://clpigcgdlooxakgatmjl.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImNscGlnY2dkbG9veGFrZ2F0bWpsIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTY5ODk3MTksImV4cCI6MjExMjU2NTcxOX0.c6YgLatO243L3tr591z0ddgVUIXcJXZOBnCGrvxNri0"

BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
ALL_AREAS = "সব থানা/উপজেলা"
TABLE_URL = f"{SUPABASE_URL}/rest/v1/donors"
HEADERS = {"apikey": SUPABASE_KEY.strip(), "Content-Type": "application/json"}
# পুরোনো JWT কী (eyJ...) হলেই শুধু Bearer পাঠাতে হয়; নতুন sb_publishable_ কী-তে পাঠালে ৪০১ আসে
if SUPABASE_KEY.strip().startswith("eyJ"):
    HEADERS["Authorization"] = f"Bearer {SUPABASE_KEY.strip()}"


def err_text(ex: Exception) -> str:
    if isinstance(ex, httpx.HTTPStatusError):
        return f"সার্ভার কোড {ex.response.status_code}: {ex.response.text[:150]}"
    return f"{type(ex).__name__}: {str(ex)[:150]}"


_BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def normalize_phone(raw: str) -> str:
    """বাংলা সংখ্যা, +880 / 880 / স্পেস সরিয়ে ১১ ডিজিটের নম্বর বানায়।"""
    p = (raw or "").translate(_BN_DIGITS)
    p = re.sub(r"[\s\-()]", "", p)
    if p.startswith("+880"):
        p = "0" + p[4:]
    elif p.startswith("880"):
        p = "0" + p[3:]
    return p


def is_valid_phone(phone: str) -> bool:
    return bool(re.match(r"^01[3-9]\d{8}$", phone))


def config_ready() -> bool:
    return "YOUR-PROJECT-ID" not in SUPABASE_URL and "YOUR-ANON" not in SUPABASE_KEY


async def fetch_donors(blood_group: str, district: str, area: str | None):
    params = {
        "select": "name,gender,blood_group,district,area,phone,is_verified,is_available",
        "blood_group": f"eq.{blood_group}",
        "district": f"eq.{district}",
        "order": "is_verified.desc,created_at.desc",
        "limit": "100",
    }
    if area and area != ALL_AREAS:
        params["area"] = f"eq.{area}"
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(TABLE_URL, headers=HEADERS, params=params)
        r.raise_for_status()
        return r.json()


async def insert_donor(data: dict) -> str:
    """'ok' / 'duplicate' / 'error' ফেরত দেয়।"""
    headers = {**HEADERS, "Prefer": "return=minimal"}
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(TABLE_URL, headers=headers, json=data)
    if r.status_code in (200, 201, 204):
        return "ok"
    if r.status_code == 409:
        return "duplicate"
    return f"সার্ভার কোড {r.status_code}: {r.text[:150]}"


REQ_URL = f"{SUPABASE_URL}/rest/v1/blood_requests"


async def fetch_requests():
    params = {
        "select": "patient_name,blood_group,units,district,hospital,contact_phone,urgency,note,created_at",
        "status": "eq.active",
        "order": "created_at.desc",
        "limit": "50",
    }
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.get(REQ_URL, headers=HEADERS, params=params)
        r.raise_for_status()
        return r.json()


async def insert_request(data: dict) -> str:
    headers = {**HEADERS, "Prefer": "return=minimal"}
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(REQ_URL, headers=headers, json=data)
    if r.status_code in (200, 201, 204):
        return "ok"
    return f"সার্ভার কোড {r.status_code}: {r.text[:150]}"


async def fetch_notices():
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(
            f"{SUPABASE_URL}/rest/v1/notices",
            headers=HEADERS,
            params={"select": "title,body", "is_active": "eq.true", "order": "created_at.desc", "limit": "3"},
        )
        r.raise_for_status()
        return r.json()


def main(page: ft.Page):
    page.title = "LifeSaver BD"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = "#121212"
    page.scroll = ft.ScrollMode.AUTO
    page.padding = 15

    # ---------- ছোট সহায়ক ফাংশন ----------
    def show_snack(msg, color="#28a745"):
        sb = ft.SnackBar(ft.Text(msg, color="white", weight="bold"), bgcolor=color)
        try:
            page.show_dialog(sb)
        except AttributeError:  # পুরোনো Flet সংস্করণ
            page.snack_bar = sb
            sb.open = True
            page.update()

    async def open_url(url: str, fallback_phone: str = ""):
        try:
            res = page.launch_url(url)
            if inspect.isawaitable(res):
                await res
            return
        except Exception:
            pass

        if fallback_phone:
            try:
                clip = getattr(page, "set_clipboard", None)
                if callable(clip):
                    res = clip(fallback_phone)
                    if inspect.isawaitable(res):
                        await res
                    show_snack(f"📋 নম্বর কপি হয়েছে: {fallback_phone}", "#fd7e14")
                    return
            except Exception:
                pass

        show_snack("⚠️ লিঙ্কটি খোলা যায়নি", "#dc3545")

    # ================= ট্যাব ১: রক্তদাতা খুঁজুন =================
    search_bg = ft.Dropdown(
        label="ব্লাড গ্রুপ",
        options=[ft.dropdown.Option(bg) for bg in BLOOD_GROUPS],
        value="O+",
        border_color="#ff4b4b",
    )
    search_dist = ft.Dropdown(
        label="জেলা",
        options=[ft.dropdown.Option(d) for d in sorted(BD_BANGLADESH_DATA)],
        border_color="#ff4b4b",
    )
    search_area = ft.Dropdown(
        label="থানা / উপজেলা",
        options=[ft.dropdown.Option(ALL_AREAS)],
        value=ALL_AREAS,
        border_color="#ff4b4b",
    )

    def on_search_dist_change(e):
        thanas = [ALL_AREAS] + BD_BANGLADESH_DATA.get(e.control.value, [])
        search_area.options = [ft.dropdown.Option(t) for t in thanas]
        search_area.value = ALL_AREAS
        page.update()

    search_dist.on_select = on_search_dist_change
    results_column = ft.Column(spacing=12)

    def donor_card(r: dict) -> ft.Container:
        phone = r.get("phone", "")
        wa_phone = "88" + phone if phone.startswith("0") else phone
        area = r.get("area") or ""
        return ft.Container(
            bgcolor="#1e1e1e",
            border=ft.Border.only(left=ft.BorderSide(5, "#ff4b4b")),
            border_radius=8,
            padding=15,
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(
                                f"👤 {r.get('name', '')}{' ✅' if r.get('is_verified') else ''}",
                                size=18,
                                weight="bold",
                                color="white",
                            ),
                            ft.Container(
                                content=ft.Text(r.get("blood_group", ""), weight="bold", color="white"),
                                bgcolor="#ff4b4b",
                                padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                                border_radius=5,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.Text(
                        f"📍 {area}, {r.get('district', '')} | লিঙ্গ: {r.get('gender', '')}"
                        + ("" if r.get("is_available", True) else " | ⏳ এখন অনুপলব্ধ"),
                        color="#cccccc",
                        size=14,
                    ),
                    ft.Row(
                        [
                            ft.Button(
                                "📞 কল দিন",
                                bgcolor="#28a745",
                                color="white",
                                on_click=lambda _, p=phone: page.run_task(open_url, f"tel:{p}", p),
                            ),
                            ft.Button(
                                "💬 WhatsApp",
                                bgcolor="#25D366",
                                color="white",
                                on_click=lambda _, wp=wa_phone, p=phone: page.run_task(open_url, f"https://wa.me/{wp}", p),
                            ),
                        ],
                        spacing=10,
                    ),
                ]
            ),
        )

    async def perform_search(e):
        if not search_dist.value:
            show_snack("⚠️ অনুগ্রহ করে জেলা নির্বাচন করুন!", "#dc3545")
            return
        if not config_ready():
            show_snack("⚠️ অ্যাপের সার্ভার সেটআপ বাকি আছে", "#dc3545")
            return

        results_column.controls.clear()
        results_column.controls.append(ft.ProgressRing())
        page.update()

        try:
            rows = await fetch_donors(search_bg.value, search_dist.value, search_area.value)
        except Exception as ex:
            results_column.controls.clear()
            results_column.controls.append(
                ft.Text(f"ডেটা আনা যায়নি।\n{err_text(ex)}", color="orange", size=14, selectable=True)
            )
            page.update()
            return

        results_column.controls.clear()
        if not rows:
            results_column.controls.append(ft.Text("কোনো ডোনার পাওয়া যায়নি।", color="orange", size=16))
        else:
            show_snack(f"🎉 {len(rows)} জন ডোনার পাওয়া গেছে!")
            results_column.controls.extend(donor_card(r) for r in rows)
        page.update()

    search_view = ft.Column(
        [
            ft.Text("🔍 রক্তদাতা খুঁজুন", size=20, weight="bold", color="#ff4b4b"),
            search_bg,
            search_dist,
            search_area,
            ft.Button("খুঁজুন", width=400, height=45, bgcolor="#ff4b4b", color="white", on_click=perform_search),
            ft.Divider(color="#333333"),
            results_column,
        ],
        spacing=15,
    )

    # ================= ট্যাব ২: ডোনার রেজিস্ট্রেশন =================
    reg_name = ft.TextField(label="পূর্ণ নাম *", border_color="#ff4b4b")
    reg_gender = ft.Dropdown(
        label="লিঙ্গ *",
        options=[ft.dropdown.Option(g) for g in ["পুরুষ", "নারী", "অন্যান্য"]],
        value="পুরুষ",
        border_color="#ff4b4b",
    )
    reg_bg = ft.Dropdown(
        label="ব্লাড গ্রুপ *",
        options=[ft.dropdown.Option(bg) for bg in BLOOD_GROUPS],
        value="O+",
        border_color="#ff4b4b",
    )
    reg_dist = ft.Dropdown(
        label="জেলা *",
        options=[ft.dropdown.Option(d) for d in sorted(BD_BANGLADESH_DATA)],
        border_color="#ff4b4b",
    )
    reg_area = ft.Dropdown(label="থানা / উপজেলা *", options=[], border_color="#ff4b4b")
    reg_phone = ft.TextField(
        label="মোবাইল নম্বর (১১ ডিজিট) *",
        keyboard_type=ft.KeyboardType.PHONE,
        border_color="#ff4b4b",
    )
    reg_consent = ft.Checkbox(
        label="আমি সম্মতি দিচ্ছি যে আমার নাম, এলাকা ও ফোন নম্বর অ্যাপে সবাইকে দেখানো হবে, "
        "এবং আমি সুস্থ ও রক্তদানের উপযুক্ত।",
    )
    reg_button = ft.Button(
        "রেজিস্টার করুন", width=400, height=45, bgcolor="#28a745", color="white"
    )

    def on_reg_dist_change(e):
        thanas = BD_BANGLADESH_DATA.get(e.control.value, ["অন্যান্য"])
        reg_area.options = [ft.dropdown.Option(t) for t in thanas]
        reg_area.value = thanas[0]
        page.update()

    reg_dist.on_select = on_reg_dist_change

    async def submit_registration(e):
        name = (reg_name.value or "").strip()
        phone = normalize_phone(reg_phone.value)

        if len(name) < 2 or not reg_dist.value or not reg_area.value or not is_valid_phone(phone):
            show_snack("⚠️ সঠিক নাম, জেলা, থানা ও ১১ ডিজিটের নম্বর দিন!", "#dc3545")
            return
        if not reg_consent.value:
            show_snack("⚠️ চালিয়ে যেতে সম্মতিতে টিক দিন", "#dc3545")
            return
        if not config_ready():
            show_snack("⚠️ অ্যাপের সার্ভার সেটআপ বাকি আছে", "#dc3545")
            return

        reg_button.disabled = True
        page.update()
        try:
            status = await insert_donor(
                {
                    "name": name,
                    "gender": reg_gender.value,
                    "blood_group": reg_bg.value,
                    "district": reg_dist.value,
                    "area": reg_area.value,
                    "phone": phone,
                }
            )
        except Exception as ex:
            status = err_text(ex)
        reg_button.disabled = False

        if status == "ok":
            reg_name.value = ""
            reg_phone.value = ""
            reg_consent.value = False
            show_snack("🎉 ডোনার হিসেবে রেজিস্ট্রেশন সফল হয়েছে!")
        elif status == "duplicate":
            show_snack("ℹ️ এই নম্বর দিয়ে আগেই রেজিস্ট্রেশন করা আছে", "#fd7e14")
        else:
            show_snack(f"⚠️ রেজিস্ট্রেশন হয়নি। {status}", "#dc3545")
        page.update()

    reg_button.on_click = submit_registration

    reg_view = ft.Column(
        [
            ft.Text("📝 ডোনার রেজিস্ট্রেশন", size=20, weight="bold", color="#ff4b4b"),
            reg_name,
            reg_gender,
            reg_bg,
            reg_dist,
            reg_area,
            reg_phone,
            reg_consent,
            reg_button,
        ],
        spacing=12,
        visible=False,
    )

    # ================= ট্যাব ৩: জরুরি রক্তের অনুরোধ =================
    rq_name = ft.TextField(label="রোগীর নাম *", border_color="#ff4b4b")
    rq_bg = ft.Dropdown(
        label="ব্লাড গ্রুপ *",
        options=[ft.dropdown.Option(b) for b in BLOOD_GROUPS],
        value="O+",
        border_color="#ff4b4b",
    )
    rq_units = ft.Dropdown(
        label="কত ব্যাগ *",
        options=[ft.dropdown.Option(str(i)) for i in range(1, 7)],
        value="1",
        border_color="#ff4b4b",
    )
    rq_dist = ft.Dropdown(
        label="জেলা *",
        options=[ft.dropdown.Option(d) for d in sorted(BD_BANGLADESH_DATA)],
        border_color="#ff4b4b",
    )
    rq_hosp = ft.TextField(label="হাসপাতালের নাম ও এলাকা *", border_color="#ff4b4b")
    rq_phone = ft.TextField(label="যোগাযোগের নম্বর *", keyboard_type=ft.KeyboardType.PHONE, border_color="#ff4b4b")
    rq_urg = ft.Dropdown(
        label="জরুরি কতটা",
        options=[ft.dropdown.Option(u) for u in ["জরুরি", "সাধারণ"]],
        value="জরুরি",
        border_color="#ff4b4b",
    )
    rq_note = ft.TextField(label="অতিরিক্ত তথ্য (কখন লাগবে ইত্যাদি)", multiline=True, border_color="#ff4b4b")
    rq_btn = ft.Button("অনুরোধ পোস্ট করুন", width=400, height=45, bgcolor="#ff4b4b", color="white")
    rq_form = ft.Column(
        [rq_name, rq_bg, rq_units, rq_dist, rq_hosp, rq_phone, rq_urg, rq_note, rq_btn],
        spacing=12,
        visible=False,
    )
    rq_list = ft.Column(spacing=12)

    def toggle_form(e):
        rq_form.visible = not rq_form.visible
        page.update()

    def request_card(r: dict) -> ft.Container:
        phone = r.get("contact_phone", "")
        urgent = r.get("urgency") == "জরুরি"
        return ft.Container(
            bgcolor="#1e1e1e",
            border_radius=8,
            padding=15,
            border=ft.Border.only(left=ft.BorderSide(5, "#ffc107" if urgent else "#6c757d")),
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(f"🆘 {r.get('patient_name', '')}", size=17, weight="bold", color="white"),
                            ft.Container(
                                content=ft.Text(
                                    f"{r.get('blood_group', '')} × {r.get('units', 1)}",
                                    weight="bold",
                                    color="white",
                                ),
                                bgcolor="#ff4b4b",
                                padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                                border_radius=5,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.Text(f"🏥 {r.get('hospital', '')}, {r.get('district', '')}", color="#cccccc", size=14),
                    ft.Text(f"{'🔴 জরুরি' if urgent else '⚪ সাধারণ'}  {r.get('note') or ''}", color="#a0a0a0", size=13),
                    ft.Button(
                        "📞 কল দিন",
                        bgcolor="#28a745",
                        color="white",
                        on_click=lambda _, p=phone: page.run_task(open_url, f"tel:{p}", p),
                    ),
                ]
            ),
        )

    async def load_requests():
        if not config_ready():
            return
        rq_list.controls.clear()
        rq_list.controls.append(ft.ProgressRing())
        page.update()
        try:
            items = await fetch_requests()
        except Exception as ex:
            rq_list.controls.clear()
            rq_list.controls.append(
                ft.Text(f"তালিকা আনা যায়নি।\n{err_text(ex)}", color="orange", size=14, selectable=True)
            )
            page.update()
            return
        rq_list.controls.clear()
        if not items:
            rq_list.controls.append(ft.Text("এখন কোনো চলমান অনুরোধ নেই।", color="#a0a0a0"))
        else:
            rq_list.controls.extend(request_card(i) for i in items)
        page.update()

    async def submit_request(e):
        phone = normalize_phone(rq_phone.value)
        if (
            len((rq_name.value or "").strip()) < 2
            or not rq_dist.value
            or not (rq_hosp.value or "").strip()
            or not is_valid_phone(phone)
        ):
            show_snack("⚠️ নাম, জেলা, হাসপাতাল ও সঠিক নম্বর দিন!", "#dc3545")
            return
        rq_btn.disabled = True
        page.update()
        try:
            status = await insert_request(
                {
                    "patient_name": rq_name.value.strip(),
                    "blood_group": rq_bg.value,
                    "units": int(rq_units.value),
                    "district": rq_dist.value,
                    "hospital": rq_hosp.value.strip(),
                    "contact_phone": phone,
                    "urgency": rq_urg.value,
                    "note": (rq_note.value or "").strip(),
                }
            )
        except Exception as ex:
            status = err_text(ex)
        rq_btn.disabled = False
        if status == "ok":
            for f in (rq_name, rq_hosp, rq_phone, rq_note):
                f.value = ""
            rq_form.visible = False
            show_snack("✅ অনুরোধ পোস্ট হয়েছে")
            await load_requests()
        else:
            show_snack(f"⚠️ পোস্ট হয়নি। {status}", "#dc3545")
        page.update()

    rq_btn.on_click = submit_request

    req_view = ft.Column(
        [
            ft.Text("🆘 জরুরি রক্তের অনুরোধ", size=20, weight="bold", color="#ff4b4b"),
            ft.Button("➕ নতুন অনুরোধ দিন", on_click=toggle_form, bgcolor="#ff4b4b", color="white"),
            rq_form,
            ft.Divider(color="#333333"),
            rq_list,
        ],
        spacing=12,
        visible=False,
    )

    # ================= নিচের নেভিগেশন বার =================
    def on_nav_change(e):
        idx = e.control.selected_index
        search_view.visible = idx == 0
        reg_view.visible = idx == 1
        req_view.visible = idx == 2
        page.update()
        if idx == 2:
            page.run_task(load_requests)

    page.navigation_bar = ft.NavigationBar(
        bgcolor="#1e1e1e",
        selected_index=0,
        on_change=on_nav_change,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.SEARCH, label="রক্তদাতা খুঁজুন"),
            ft.NavigationBarDestination(icon=ft.Icons.PERSON_ADD, label="রেজিস্ট্রেশন"),
            ft.NavigationBarDestination(icon=ft.Icons.EMERGENCY, label="অনুরোধ"),
        ],
    )

    header = ft.Container(
        content=ft.Column(
            [
                ft.Text("🩸 LifeSaver BD", size=26, weight="bold", color="#ff4b4b"),
                ft.Text("জরুরি মুহূর্তে রক্তদাতা খুঁজুন সহজেই", size=13, color="#a0a0a0"),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        alignment=ft.Alignment.CENTER,
        padding=ft.Padding.only(bottom=10),
    )

    notice_box = ft.Column(spacing=6)

    async def load_notices():
        if not config_ready():
            return
        try:
            notices = await fetch_notices()
            notice_box.controls.clear()
            for n in notices:
                notice_box.controls.append(
                    ft.Container(
                        bgcolor="#3a2a00",
                        border_radius=8,
                        padding=10,
                        content=ft.Text(
                            f"📢 {n['title']}" + (f" — {n['body']}" if n.get("body") else ""),
                            color="#ffc107",
                            size=13,
                        ),
                    )
                )
            page.update()
        except Exception:
            pass

    page.add(header, notice_box, search_view, reg_view, req_view)
    page.run_task(load_notices)


ft.run(main)