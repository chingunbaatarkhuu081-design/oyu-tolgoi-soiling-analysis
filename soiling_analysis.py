"""
Nарны модулийн бохирдлын шинжилгээ
Solar Module Soiling Analysis — Oyu Tolgoi Mine, Mongolia

Эх сурвалж / Data source:
    ATESS сервер 2025 оны жилийн тайлан (OyuTolgoi_Magazine_Solar_2025.xls)
    PVsyst Meteonorm 8.0 — GlobEff утгууд (VC4-Report_Khanbogd_Simulation.pdf)

Стандарт / Standard:
    IEC 61724-1:2021 — Photovoltaic system performance

Зохиогч / Author:
    Chingun, MUST — School of Mechanical and Transportation Engineering
"""

# =============================================================================
# 1. ОРОЛТЫН ПАРАМЕТРҮҮД / INPUT PARAMETERS
# =============================================================================

# Системийн техникийн үзүүлэлт / System technical specifications
P_PANEL = 45.3      # кВт  — суурилуулсан нийт хүч (75 × JinKo 605W)
P_INV   = 30.0      # кВт  — ATESS HPS30 инвертерийн AC гаралт
P_DG    = 26.4      # кВт  — CAT DE33E0: 33кВА × 0.8 (power factor)
BAT_CAP = 215.0     # кВт·ц — батерейний нийт багтаамж (28 × BR100T 7.68кВт·ц)
SOC_MAX = 0.80      # —    — батерейний дээд SOC хязгаар
SOC_MIN = 0.30      # —    — батерейний доод SOC хязгаар
FC      = 8.0       # л/цаг — CAT DE33E0 түлшний хэрэглээ (75% ачаалал)

# Эдийн засгийн параметрүүд / Economic parameters
FUEL_PRICE  = 3200  # ₮/л
CLEAN_COST  = 50000 # ₮/цэвэрлэгээ
N_CLEANINGS = 9     # жилийн цэвэрлэгээний тоо (3–11-р сар)

# Температурын коэффициент / Temperature coefficient
TEMP_COEFF = 0.003  # /°C — JinKo Solar JKM605N-78HL4-BDV паспорт (−0.30%/°C)

# =============================================================================
# 2. САРЫН ОРОЛТЫН ӨГӨГДӨЛ / MONTHLY INPUT DATA
# =============================================================================

# PVsyst Meteonorm 8.0 — Хanbogd site, GlobEff (кВт·ц/м²/сар)
GLOB_EFF = {
    1: 136.3, 2: 137.5, 3: 188.8, 4: 178.9,
    5: 167.8, 6: 166.7, 7: 161.1, 8: 158.5,
    9: 162.6, 10: 172.8, 11: 145.1, 12: 123.8
}

# Сарын өдрийн тоо / Days per month
DAYS = {1:31,2:28,3:31,4:30,5:31,6:30,7:31,8:31,9:30,10:31,11:30,12:31}

# ATESS сервер 2025 — сарын нийт цахилгаан үйлдвэрлэл (кВт·ц)
# Эх: OyuTolgoi_Magazine_Solar_MagazineSolar__-_2025.xls, Hps Data хэсэг
E_ACTUAL_2025 = {
    1:  4369.7,  2:  4573.7,  3:  4256.0,  4:  2570.2,
    5:  2101.6,  6:  1806.2,  7:  1914.3,  8:  2008.9,
    9:  2175.6, 10:  2867.2, 11:  3933.8, 12:  4729.5
}

# Модулийн дундаж температур сар бүр (°C) — Mongolian weather data
T_MODULE = {
    1: 12, 2: 14, 3: 25, 4: 38, 5: 48, 6: 55,
    7: 60, 8: 57, 9: 45, 10: 30, 11: 18, 12: 10
}

MONTH_NAMES = {
    1:'1-р',2:'2-р',3:'3-р',4:'4-р',5:'5-р',6:'6-р',
    7:'7-р',8:'8-р',9:'9-р',10:'10-р',11:'11-р',12:'12-р'
}

# =============================================================================
# 3. ТООЦООЛЛЫН ФУНКЦҮҮД / CALCULATION FUNCTIONS
# =============================================================================

def calc_psh(month):
    """
    PSH (Peak Sun Hours) тооцоолол
    PSH = GlobEff / өдрийн тоо
    """
    return GLOB_EFF[month] / DAYS[month]


def calc_pr_actual(month):
    """
    Бодит PR тооцоолол — IEC 61724-1
    PR = E_actual / (P_panel × PSH × n)
    """
    psh = calc_psh(month)
    e_theory = P_PANEL * psh * DAYS[month]
    return E_ACTUAL_2025[month] / e_theory


def calc_pr_clean():
    """
    PR_clean тодорхойлол
    2025 оны 1–2-р сарын дундаж:
      - 3–10-р сарын тооцооллын өмнөх өгөгдөл → цаглалтын хувьд зөв
      - Өвлийн улирал → температурын тохируулга = 0
      - Батерейний хаягдал хамгийн бага (15.6%, 18.6%)
    """
    pr_jan = calc_pr_actual(1)
    pr_feb = calc_pr_actual(2)
    return (pr_jan + pr_feb) / 2


def calc_eta_soiling(month, pr_clean):
    """
    Сарын η_soiling тооцоолол
    Нийт алдагдлаас температурын хэсгийг тусгаарлах

    η_total  = 1 − PR_actual / PR_clean
    ΔT       = 0.003 × max(T_module − 25, 0)   [Jinko −0.30%/°C]
    η_soiling = max(0, η_total − ΔT)
    """
    pr = calc_pr_actual(month)
    eta_total = 1 - pr / pr_clean
    delta_t = TEMP_COEFF * max(T_MODULE[month] - 25, 0)
    return max(0.0, eta_total - delta_t)


def calc_monthly_fuel(month, pr_clean):
    """
    Сарын нэмэлт DG зарцуулалт тооцоолол

    ΔE     = P × PSH × PR_clean × η_soiling   [кВт·ц/өдөр]
    t_DG   = ΔE / P_DG                         [цаг/өдөр]
    F      = t_DG × FC × n                     [л/сар]
    """
    psh = calc_psh(month)
    eta = calc_eta_soiling(month, pr_clean)

    e_clean_day = P_PANEL * psh * pr_clean
    delta_e_day = e_clean_day * eta          # бохирдлоос үүдэлтэй дутагдал

    t_dg_day    = delta_e_day / P_DG         # генераторын нэмэлт ажлын цаг
    fuel_month  = t_dg_day * FC * DAYS[month]
    cost_month  = fuel_month * FUEL_PRICE

    return {
        'psh':          round(psh, 3),
        'pr_actual':    round(calc_pr_actual(month), 3),
        'pr_clean':     round(pr_clean, 3),
        'eta_soiling':  round(eta, 4),
        'e_clean_day':  round(e_clean_day, 1),
        'delta_e_day':  round(delta_e_day, 1),
        'delta_soc_pct':round(delta_e_day / BAT_CAP * 100, 1),
        't_dg_day':     round(t_dg_day, 2),
        'fuel_month':   round(fuel_month, 1),
        'cost_month':   round(cost_month),
    }


def calc_soc_alarm(month, pr_clean):
    """
    Генератор асах хугацаа тооцоолол
    t_ген = (SOC_MAX − SOC_MIN) / ΔSOC_өдөр
    """
    r = calc_monthly_fuel(month, pr_clean)
    if r['delta_soc_pct'] > 0:
        return round((SOC_MAX - SOC_MIN) * 100 / r['delta_soc_pct'], 1)
    return None


# =============================================================================
# 4. ҮНДСЭн ТООЦООЛОЛ / MAIN CALCULATION
# =============================================================================

def run():
    pr_clean = calc_pr_clean()

    print("=" * 72)
    print("АЛХАМ 1: PR_clean тодорхойлол")
    print("=" * 72)
    pr1 = calc_pr_actual(1)
    pr2 = calc_pr_actual(2)
    print(f"  PR_2025-01 = {E_ACTUAL_2025[1]:.1f} / "
          f"({P_PANEL} × {calc_psh(1):.3f} × {DAYS[1]}) = {pr1:.3f}")
    print(f"  PR_2025-02 = {E_ACTUAL_2025[2]:.1f} / "
          f"({P_PANEL} × {calc_psh(2):.3f} × {DAYS[2]}) = {pr2:.3f}")
    print(f"  PR_clean   = ({pr1:.3f} + {pr2:.3f}) / 2 = {pr_clean:.3f}")

    print()
    print("=" * 72)
    print("АЛХАМ 2–3: Сарын η_soiling ба нэмэлт DG зарцуулалт")
    print(f"  P_DG = {P_DG} кВт (CAT DE33E0: 33кВА × 0.8pf)")
    print("=" * 72)
    print(f"  {'Сар':>6} | {'PR_act':>7} | {'η_soil':>8} | "
          f"{'ΔE/өд':>8} | {'ΔSOC%':>7} | {'t_DG':>6} | "
          f"{'F л/сар':>9} | {'₮/сар':>12}")
    print("  " + "-" * 78)

    results = {}
    total_fuel = 0
    total_cost = 0

    for m in range(1, 13):
        r = calc_monthly_fuel(m, pr_clean)
        results[m] = r
        total_fuel += r['fuel_month']
        total_cost += r['cost_month']
        flag = " ←" if r['eta_soiling'] > 0.20 else ""
        print(f"  {MONTH_NAMES[m]:>6} | {r['pr_actual']:>7.3f} | "
              f"{r['eta_soiling']*100:>7.1f}% | "
              f"{r['delta_e_day']:>8.1f} | {r['delta_soc_pct']:>6.1f}% | "
              f"{r['t_dg_day']:>6.2f} | {r['fuel_month']:>9.1f} | "
              f"{r['cost_month']:>12,.0f}{flag}")

    print("  " + "-" * 78)
    print(f"  {'НИЙТ':>6} | {'':>7} | {'':>8} | {'':>8} | "
          f"{'':>7} | {'':>6} | {total_fuel:>9.1f} | {total_cost:>12,.0f}")

    print()
    print("=" * 72)
    print("АЛХАМ 4: Дохиоллын босго — 3-р сарын жишээ")
    print("=" * 72)
    r3 = results[3]
    t_alarm = calc_soc_alarm(3, pr_clean)
    print(f"  ΔE/өдөр   = {r3['delta_e_day']} кВт·ц")
    print(f"  ΔSOC/өдөр = {r3['delta_e_day']:.1f} / {BAT_CAP} × 100 "
          f"= {r3['delta_soc_pct']}%/өдөр")
    print(f"  t_ген     = (80−30) / {r3['delta_soc_pct']} = {t_alarm} өдөр")
    alarm_ok = "✓ зөв" if t_alarm and t_alarm <= 2 else "⚠ хянах"
    print(f"  48 цагийн дохиолол: {alarm_ok}")

    print()
    print("=" * 72)
    print("АЛХАМ 5: Эдийн засгийн үр дүн")
    print("=" * 72)
    clean_total = N_CLEANINGS * CLEAN_COST
    ratio = total_cost / clean_total
    fuel_311 = sum(results[m]['fuel_month'] for m in range(3, 12))
    cost_311 = sum(results[m]['cost_month'] for m in range(3, 12))
    print(f"  Жилийн нийт нэмэлт түлш:          {total_fuel:>10,.1f} л")
    print(f"  Жилийн нийт нэмэлт зардал:         {total_cost:>10,.0f} ₮")
    print(f"  3–11-р сарын нэмэлт зардал:        {cost_311:>10,.0f} ₮ "
          f"({cost_311/total_cost*100:.0f}%)")
    print(f"  Цэвэрлэгээний нийт зардал "
          f"({N_CLEANINGS}×):   {clean_total:>10,.0f} ₮")
    print(f"  Үр ашгийн харьцаа:                 {ratio:>10.1f}x")

    return results, pr_clean


if __name__ == "__main__":
    results, pr_clean = run()
