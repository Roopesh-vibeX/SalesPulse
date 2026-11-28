"""Apriori algorithm written from scratch (DWDM Unit III: association rules)."""
import math
from itertools import combinations


def frequent_itemsets(baskets, min_support, max_len=3):
    """Return {itemset: count} for every item combination that is frequent enough."""
    n = len(baskets)
    if n == 0:
        return {}
    min_count = max(1, math.ceil(min_support * n))

    # Level 1: count every single item
    item_counts = {}
    for basket in baskets:
        for item in basket:
            key = frozenset([item])
            item_counts[key] = item_counts.get(key, 0) + 1

    current = {s: c for s, c in item_counts.items() if c >= min_count}
    frequent = dict(current)

    k = 2
    while current and k <= max_len:
        # Join step: combine frequent (k-1)-itemsets into k-item candidates
        previous = list(current)
        candidates = set()
        for i in range(len(previous)):
            for j in range(i + 1, len(previous)):
                union = previous[i] | previous[j]
                # Prune step: every smaller subset must itself be frequent
                if len(union) == k and all(
                    frozenset(sub) in current for sub in combinations(union, k - 1)
                ):
                    candidates.add(union)

        # Count how many baskets contain each candidate
        counts = dict.fromkeys(candidates, 0)
        for basket in baskets:
            for candidate in candidates:
                if candidate <= basket:
                    counts[candidate] += 1

        current = {s: c for s, c in counts.items() if c >= min_count}
        frequent.update(current)
        k += 1

    return frequent


def association_rules(frequent, n, min_confidence, min_lift):
    """Turn frequent itemsets into 'if A then B' rules with support, confidence, lift."""
    rules = []
    for itemset, count in frequent.items():
        if len(itemset) < 2:
            continue
        for size in range(1, len(itemset)):
            for left in combinations(sorted(itemset), size):
                antecedent = frozenset(left)
                consequent = itemset - antecedent

                confidence = count / frequent[antecedent]
                lift = confidence / (frequent[consequent] / n)

                if confidence >= min_confidence and lift >= min_lift:
                    rules.append({
                        "antecedent": sorted(antecedent),
                        "consequent": sorted(consequent),
                        "support": round(count / n * 100, 1),
                        "confidence": round(confidence * 100, 1),
                        "lift": round(lift, 2),
                    })

    rules.sort(key=lambda r: (r["lift"], r["confidence"]), reverse=True)
    return rules


def run_apriori(baskets, min_support=0.02, min_confidence=0.25, min_lift=1.1, max_len=3):
    frequent = frequent_itemsets(baskets, min_support, max_len)
    return association_rules(frequent, len(baskets), min_confidence, min_lift)