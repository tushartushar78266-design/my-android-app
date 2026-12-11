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
HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
}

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
        "select": "name,gender,blood_group,district,area,phone",
        "blood_group": f"eq.{blood_group}",
        "district": f"eq.{district}",
        "order": "created_at.desc",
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
    return "error"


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

    async def open_url(url: str):
        try:
            res = page.launch_url(url)
            if inspect.isawaitable(res):
                await res
        except Exception:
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
                            ft.Text(f"👤 {r.get('name', '')}", size=18, weight="bold", color="white"),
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
                        f"📍 {area}, {r.get('district', '')} | লিঙ্গ: {r.get('gender', '')}",
                        color="#cccccc",
                        size=14,
                    ),
                    ft.Row(
                        [
                            ft.Button(
                                "📞 কল দিন",
                                bgcolor="#28a745",
                                color="white",
                                on_click=lambda _, p=phone: page.run_task(open_url, f"tel:{p}"),
                            ),
                            ft.Button(
                                "💬 WhatsApp",
                                bgcolor="#25D366",
                                color="white",
                                on_click=lambda _, wp=wa_phone: page.run_task(open_url, f"https://wa.me/{wp}"),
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
        except Exception:
            results_column.controls.clear()
            results_column.controls.append(
                ft.Text("ইন্টারনেট সংযোগ চেক করে আবার চেষ্টা করুন।", color="orange", size=16)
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
        except Exception:
            status = "error"
        reg_button.disabled = False

        if status == "ok":
            reg_name.value = ""
            reg_phone.value = ""
            reg_consent.value = False
            show_snack("🎉 ডোনার হিসেবে রেজিস্ট্রেশন সফল হয়েছে!")
        elif status == "duplicate":
            show_snack("ℹ️ এই নম্বর দিয়ে আগেই রেজিস্ট্রেশন করা আছে", "#fd7e14")
        else:
            show_snack("⚠️ রেজিস্ট্রেশন হয়নি। ইন্টারনেট চেক করে আবার চেষ্টা করুন", "#dc3545")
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

    # ================= নিচের নেভিগেশন বার =================
    def on_nav_change(e):
        idx = e.control.selected_index
        search_view.visible = idx == 0
        reg_view.visible = idx == 1
        page.update()

    page.navigation_bar = ft.NavigationBar(
        bgcolor="#1e1e1e",
        selected_index=0,
        on_change=on_nav_change,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.SEARCH, label="রক্তদাতা খুঁজুন"),
            ft.NavigationBarDestination(icon=ft.Icons.PERSON_ADD, label="রেজিস্ট্রেশন"),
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

    page.add(header, search_view, reg_view)


ft.run(main)
