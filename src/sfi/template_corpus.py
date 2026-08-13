"""A corpus of contracts from one template — the worst case for distinguishability.

Every contract follows the same form: identical section headings, identical
boilerplate, identical standard clauses. Only the particulars differ — number,
parties, dates, amounts, deadlines, penalty rate — plus the presence of two
optional clauses.

The data is deliberately hostile: roughly two thirds of the paragraphs in each
contract are byte-identical to paragraphs in all the others. The text is
Russian legal boilerplate and is part of the dataset, not of the code.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

COMPANIES = (
    "ООО «Северный ветер»", "АО «Промтехснаб»", "ООО «Гранит-Строй»",
    "ЗАО «Первая логистическая»", "ООО «Апрель»", "АО «Мосэнергоремонт»",
    "ООО «Технопарк-Инвест»", "ООО «Балтийский берег»", "АО «Сибуглемаш»",
    "ООО «Верхневолжская торговая компания»", "ООО «Стройпуть»",
    "АО «Единая сервисная сеть»", "ООО «Метрополь-Групп»", "ООО «Ветразь»",
)
CITIES = ("Москва", "Санкт-Петербург", "Казань", "Новосибирск", "Екатеринбург")

#: Paragraphs identical across every contract. Their share is what creates the stress.
FIXED = {
    "subject_head": "1. ПРЕДМЕТ ДОГОВОРА",
    "subject_1": (
        "1.1. Поставщик обязуется передать в собственность Покупателя товар, "
        "а Покупатель обязуется принять этот товар и уплатить за него "
        "определённую настоящим договором денежную сумму."
    ),
    "subject_2": (
        "1.2. Наименование, ассортимент, количество и цена товара определяются "
        "Спецификацией, являющейся неотъемлемой частью настоящего договора."
    ),
    "price_head": "2. ЦЕНА ДОГОВОРА И ПОРЯДОК РАСЧЁТОВ",
    "price_3": "2.3. Все расчёты по настоящему договору производятся в рублях Российской Федерации.",
    "delivery_head": "3. СРОКИ И УСЛОВИЯ ПОСТАВКИ",
    "delivery_2": (
        "3.2. Доставка товара осуществляется силами и за счёт Поставщика до склада "
        "Покупателя, если иное не согласовано сторонами дополнительно."
    ),
    "liability_head": "4. ОТВЕТСТВЕННОСТЬ СТОРОН",
    "liability_2": (
        "4.2. Общий размер неустойки, подлежащей уплате по настоящему договору, "
        "не может превышать десяти процентов от общей суммы договора."
    ),
    "force_head": "5. ОБСТОЯТЕЛЬСТВА НЕПРЕОДОЛИМОЙ СИЛЫ",
    "force_1": (
        "5.1. Стороны освобождаются от ответственности за частичное или полное "
        "неисполнение обязательств по настоящему договору, если оно явилось "
        "следствием обстоятельств непреодолимой силы, возникших после заключения "
        "договора в результате событий чрезвычайного характера, которые стороны "
        "не могли предвидеть и предотвратить разумными мерами."
    ),
    "final_head": "6. ЗАКЛЮЧИТЕЛЬНЫЕ ПОЛОЖЕНИЯ",
    "final_1": (
        "6.1. Настоящий договор вступает в силу с момента его подписания обеими "
        "сторонами и действует до полного исполнения сторонами своих обязательств."
    ),
    "final_2": (
        "6.2. Все изменения и дополнения к настоящему договору действительны при "
        "условии, что они совершены в письменной форме и подписаны уполномоченными "
        "представителями сторон."
    ),
    "requisites_head": "7. АДРЕСА И РЕКВИЗИТЫ СТОРОН",
}

#: Optional clauses — present in some contracts and not others.
OPTIONAL = {
    "quality": (
        "3.3. Качество поставляемого товара должно соответствовать действующим "
        "государственным стандартам и подтверждаться сертификатами соответствия."
    ),
    "arbitration": (
        "6.3. Споры, не урегулированные путём переговоров, передаются на "
        "рассмотрение арбитражного суда по месту нахождения ответчика."
    ),
}


@dataclass(frozen=True)
class TemplateContract:
    number: int
    objects: tuple[str, ...]


def build_contract(number: int, rng: random.Random) -> TemplateContract:
    supplier, buyer = rng.sample(COMPANIES, 2)
    city = rng.choice(CITIES)
    day, month, year = rng.randrange(1, 29), rng.randrange(1, 13), rng.choice((2024, 2025, 2026))
    amount = rng.randrange(150, 9000) * 1000
    payment_days = rng.choice((5, 7, 10, 14, 20, 30))
    delivery_days = rng.choice((10, 15, 20, 30, 45, 60))
    penalty = rng.choice(("0,01", "0,05", "0,1", "0,2", "0,5"))

    items: list[str] = [
        f"ДОГОВОР ПОСТАВКИ № {number:04d}",
        f"г. {city}«{day:02d}» {month:02d} {year} г.",
        (
            f"{supplier}, именуемое в дальнейшем «Поставщик», в лице генерального "
            f"директора, действующего на основании Устава, с одной стороны, и "
            f"{buyer}, именуемое в дальнейшем «Покупатель», с другой стороны, "
            f"заключили настоящий договор о нижеследующем."
        ),
        FIXED["subject_head"],
        FIXED["subject_1"],
        FIXED["subject_2"],
        FIXED["price_head"],
        f"2.1. Общая сумма настоящего договора составляет {amount:,} рублей, включая НДС.".replace(",", " "),
        f"2.2. Оплата производится в течение {payment_days} банковских дней с даты подписания акта.",
        FIXED["price_3"],
        FIXED["delivery_head"],
        f"3.1. Поставка товара осуществляется в течение {delivery_days} календарных дней.",
        FIXED["delivery_2"],
    ]
    if rng.random() < 0.5:
        items.append(OPTIONAL["quality"])

    items += [
        FIXED["liability_head"],
        f"4.1. За нарушение сроков поставки Поставщик уплачивает пеню в размере {penalty} процента за каждый день просрочки.",
        FIXED["liability_2"],
        FIXED["force_head"],
        FIXED["force_1"],
        FIXED["final_head"],
        FIXED["final_1"],
        FIXED["final_2"],
    ]
    if rng.random() < 0.5:
        items.append(OPTIONAL["arbitration"])

    items += [
        FIXED["requisites_head"],
        f"Поставщик: {supplier}, ИНН {rng.randrange(7700000000, 7799999999)}, р/с {rng.randrange(40702810000000000000, 40702810999999999999)}.",
        f"Покупатель: {buyer}, ИНН {rng.randrange(7700000000, 7799999999)}, р/с {rng.randrange(40702810000000000000, 40702810999999999999)}.",
    ]
    return TemplateContract(number=number, objects=tuple(items))


def build_template_corpus(count: int = 40, seed: int = 20260812) -> list[list[str]]:
    rng = random.Random(seed)
    return [list(build_contract(number + 1, rng).objects) for number in range(count)]


def fixed_share(documents: list[list[str]]) -> float:
    """Share of paragraphs that appear verbatim in more than one document."""
    from collections import Counter

    seen: Counter = Counter()
    for items in documents:
        for item in set(items):
            seen[item] += 1
    total = sum(len(items) for items in documents)
    shared = sum(1 for items in documents for item in items if seen[item] > 1)
    return shared / total if total else 0.0
