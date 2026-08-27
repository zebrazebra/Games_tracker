# -*- coding: utf-8 -*-
"""
تحليل إحصائي لنتائج اللعبة المسجلة في game_results.csv
يفحص: توزيع النتائج، اختبار العشوائية (Chi-Square)، السلاسل المتتالية (Runs Test)،
وأطول متتالية لنفس النتيجة (Streaks) مقارنة بما هو متوقع في نظام عشوائي حقيقي.

الاستخدام:
    python analyze.py
"""

import pandas as pd
import numpy as np
from scipy import stats
import matplotlib.pyplot as plt

import config


def load_data(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, encoding="utf-8-sig")
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


def frequency_and_chi_square(df: pd.DataFrame):
    print("=" * 60)
    print("1) توزيع تكرار النتائج + اختبار Chi-Square للعشوائية")
    print("=" * 60)

    counts = df["raw_text"].value_counts()
    print(counts)

    if len(counts) < 2:
        print("عدد الفئات المختلفة قليل جدًا لإجراء اختبار Chi-Square موثوق.")
        return

    observed = counts.values
    expected = np.full_like(observed, fill_value=observed.sum() / len(observed), dtype=float)

    chi2, p_value = stats.chisquare(f_obs=observed, f_exp=expected)
    print(f"\nChi-Square statistic = {chi2:.3f}")
    print(f"p-value = {p_value:.4f}")

    if p_value < 0.05:
        print(">> p-value أقل من 0.05: التوزيع يختلف بشكل ملحوظ عن التوزيع المتساوي المتوقع من نظام عشوائي بحت.")
        print("   (هذا لا يثبت تلاعبًا بحد ذاته، لكنه مؤشر يستحق مزيدًا من العينات للتأكيد)")
    else:
        print(">> p-value أكبر من أو يساوي 0.05: لا يوجد دليل إحصائي كافٍ على انحراف التوزيع عن العشوائية.")

    # رسم بياني
    plt.figure(figsize=(10, 5))
    counts.sort_index().plot(kind="bar")
    plt.title("توزيع تكرار نتائج اللعبة")
    plt.xlabel("النتيجة")
    plt.ylabel("عدد المرات")
    plt.tight_layout()
    plt.savefig("frequency_distribution.png")
    print("\nتم حفظ الرسم البياني في frequency_distribution.png")


def runs_test(df: pd.DataFrame):
    print("\n" + "=" * 60)
    print("2) اختبار السلاسل (Runs Test) - يحتاج outcome_class معرّفًا في config.py")
    print("=" * 60)

    seq = df["outcome_class"].dropna()
    if len(seq) < 20:
        print("عدد النتائج المصنّفة (فوز/خسارة) قليل جدًا (<20) لإجراء اختبار موثوق. تخطي.")
        return

    seq = seq.astype(int).values
    n1 = (seq == 1).sum()
    n0 = (seq == 0).sum()

    # عدد السلاسل (runs) الفعلي
    runs = 1 + np.sum(seq[1:] != seq[:-1])

    # القيمة المتوقعة والتباين تحت فرضية العشوائية التامة
    n = n1 + n0
    expected_runs = (2 * n1 * n0) / n + 1
    variance_runs = (2 * n1 * n0 * (2 * n1 * n0 - n)) / (n ** 2 * (n - 1))

    if variance_runs <= 0:
        print("لا يمكن حساب الاختبار (تباين غير صالح، ربما كل النتائج من نوع واحد).")
        return

    z = (runs - expected_runs) / np.sqrt(variance_runs)
    p_value = 2 * (1 - stats.norm.cdf(abs(z)))

    print(f"عدد الجولات المصنّفة: {n} (فوز: {n1}, خسارة: {n0})")
    print(f"عدد السلاسل الفعلي: {runs}")
    print(f"عدد السلاسل المتوقع (عشوائي بحت): {expected_runs:.2f}")
    print(f"Z-score = {z:.3f}, p-value = {p_value:.4f}")

    if p_value < 0.05:
        if runs < expected_runs:
            print(">> عدد السلاسل أقل من المتوقع بشكل ملحوظ: النتائج تميل للتجمّع في متتاليات طويلة")
            print("   أكثر مما يُتوقع من نظام عشوائي حقيقي (نمط غير عشوائي محتمل).")
        else:
            print(">> عدد السلاسل أكثر من المتوقع بشكل ملحوظ: النتائج تتبدّل أكثر مما يُتوقع")
            print("   من نظام عشوائي حقيقي (نمط غير عشوائي محتمل).")
    else:
        print(">> لا يوجد دليل إحصائي كافٍ على وجود نمط غير عشوائي في تسلسل الفوز/الخسارة.")


def streak_analysis(df: pd.DataFrame):
    print("\n" + "=" * 60)
    print("3) تحليل أطول متتالية لنفس النتيجة (Streaks)")
    print("=" * 60)

    seq = df["raw_text"].values
    if len(seq) < 5:
        print("عدد النتائج قليل جدًا. تخطي.")
        return

    streaks = []
    current_len = 1
    for i in range(1, len(seq)):
        if seq[i] == seq[i - 1]:
            current_len += 1
        else:
            streaks.append(current_len)
            current_len = 1
    streaks.append(current_len)

    max_streak = max(streaks)
    avg_streak = np.mean(streaks)

    print(f"أطول متتالية لنفس النتيجة: {max_streak} مرات متتالية")
    print(f"متوسط طول المتتاليات: {avg_streak:.2f}")
    print("(في نظام عشوائي بحت، المتتاليات الطويلة جدًا نادرة إحصائيًا -")
    print(" كلما زاد عدد العينات، كلما كانت المقارنة مع التوقع النظري أدق)")


def main():
    df = load_data(config.OUTPUT_CSV)
    print(f"عدد النتائج المسجلة: {len(df)}")
    print(f"الفترة الزمنية: من {df['timestamp'].min()} إلى {df['timestamp'].max()}\n")

    frequency_and_chi_square(df)
    runs_test(df)
    streak_analysis(df)

    print("\n" + "=" * 60)
    print("ملاحظة مهمة")
    print("=" * 60)
    print("هذه الاختبارات إحصائية احتمالية وليست إثباتًا قاطعًا للتلاعب أو عدمه.")
    print("كلما زاد عدد الجولات المسجلة (مئات إلى آلاف)، زادت موثوقية النتائج.")


if __name__ == "__main__":
    main()
