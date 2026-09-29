# The Equity Scorecard in Plain English

*A guide for someone who has never studied finance. No jargon is used before it is explained.*

---

## 1. What is this project?

When you buy a share of a company you become a very small owner of it. The hard question is **which
companies are worth owning**. Answering that normally means reading hundreds of pages of accounts.

This project does that reading automatically for about 116 of India's biggest listed companies. It:

1. **Collects** each company's accounts and daily share prices from the internet (Yahoo Finance).
2. **Measures** their health with standard ratios (explained below).
3. **Scores** every company from 0 to 100 on five topics.
4. **Explains** the result in ordinary sentences, and **warns** you when a number is misleading.

Think of it as a **school report card for companies**, with the teacher's comments written in plain language.
It is a research aid, **not** advice to buy or sell anything.

---

## 2. The three documents every company publishes

Once a year a company publishes three statements. Everything in this project is built from them.

| Statement | Everyday analogy | Answers the question |
|---|---|---|
| **Income statement** | Your yearly *salary slip* | Did the company earn more than it spent this year? |
| **Balance sheet** | A snapshot of *everything you own and owe* on one day | What does it own, what does it owe, what is left for the owners? |
| **Cash-flow statement** | Your *bank statement* | How much real cash came in and went out? |

Key words:
- **Revenue** (sales): total money customers paid.
- **Profit / net income**: what is left after *all* costs, interest and tax.
- **EBITDA**: profit before interest, tax and wear-and-tear costs. A rough measure of what the core business earns.
- **Assets**: things the company owns. **Liabilities**: things it owes. **Equity**: assets minus liabilities, i.e. what really belongs to the shareholders. *(Like a house worth 1 crore with a 60 lakh loan: your equity is 40 lakh.)*
- **Debt**: borrowed money that must be repaid with interest.
- **Free cash flow**: cash left after paying for the machinery and buildings needed to keep the business running. It is the money that could actually be given to owners or used to repay debt.

**Why cash matters:** profit is an accounting opinion; cash is a fact. A company can show a profit and still run out of money.

---

## 3. The five report-card subjects (pillars)

### Pillar 1 - Profitability: "Does it make good money from what it sells?"
- **Margins** = profit per rupee of sales. If a shop sells goods for Rs 100 and keeps Rs 12 after everything, its net margin is 12%. Higher is better because the business has more cushion.
- **ROE (return on equity)**: profit divided by the owners' money in the business. Rs 15 a year on Rs 100 invested = 15%. Compare it with a bank deposit: if a business cannot beat a fixed deposit it is not rewarding its owners for the risk.
- **ROA / ROCE**: the same idea measured against everything the company owns, or against all the money (owners' + borrowed) put to work.

### Pillar 2 - Growth: "Is it getting bigger?"
- Year-on-year growth of sales, profit and EBITDA.
- **3-year CAGR** (average yearly growth over three years) so one lucky or unlucky year does not fool us.
- Growth matters because a company that keeps growing usually becomes more valuable.

### Pillar 3 - Financial health: "Would it survive a bad year?"
- **Debt to equity** and **net debt to EBITDA**: how heavy is the debt compared with what the company owns and earns? *Net debt to EBITDA of 3 means it would take about 3 years of core earnings to pay off its debt.* Above about 4 is worrying. A negative number means it has more cash than debt, which is safest.
- **Interest coverage**: profit divided by yearly interest. Coverage of 1 means every rupee of profit goes to the lender. Below 1.5 is thin ice.
- **Current ratio**: money it will receive soon versus bills due soon. Below 1 means it may struggle to pay upcoming bills.
- **Free-cash-flow margin and cash conversion**: does profit turn into real cash?
- **Piotroski F-score (0 to 9)**: a famous checklist by Professor Joseph Piotroski. The company earns 1 point for each "yes": profitable? generates cash? profit rising? cash exceeds profit (a sign the profit is real)? debt falling? bills easier to pay? not issuing new shares? margins improving? using assets more efficiently? **8-9 is strong, 0-3 is weak.** It is the "is everything moving in the right direction?" test.

### Pillar 4 - Valuation: "Is the price fair?"
A great company can still be a bad purchase if you overpay. **Higher score here = cheaper.**
- **Market cap**: share price x number of shares = what the whole company costs on the stock market.
- **P/E (price to earnings)**: price divided by yearly profit. P/E of 20 means you pay Rs 20 for every Rs 1 of yearly profit. Lower is cheaper, but only compare within the same industry.
- **P/B (price to book)**: price compared with what the owners' equity is worth on paper.
- **EV/EBITDA**: like P/E but it also counts the company's debt (buying a company means taking over its loans).
- **FCF yield**: free cash flow divided by market cap. A 6% FCF yield is like the company "paying" you 6% in real cash each year.
We use **today's price**, not the price from the last year-end, so the score reflects what you would pay now.

### Pillar 5 - Momentum: "Has the market been warming to it?"
- **12-1 month return**: how much the price rose over the last year, *ignoring the most recent month* (recent moves tend to partly reverse, which is what researchers found).
- **6-month return, price versus its 200-day average, 50-day versus 200-day average, MACD**: different ways of asking "is the trend up?". The *200-day average* is just the average price of the last 200 trading days; a price above it is called an uptrend.
- **Volatility** (how wildly the price swings) and **maximum drawdown** (the worst fall from a peak in the last year): lower risk scores higher.
Momentum tells you about *price behaviour*, not business quality.

---

## 4. How the 0-100 number is calculated

1. Each measure is **ranked against companies in the same sector**. Banks are compared with banks, software firms with software firms, because a "normal" debt level for a power company would be alarming for an IT company.
2. The rank becomes 0-100: the best in the group gets 100, the worst 0, the middle about 50. So **80 means "better than about 80% of its peers"**. This is why scores are *relative*: in a weak sector the best company can still have problems.
3. For measures where lower is better (debt, P/E, volatility) the ranking is flipped.
4. A pillar is the average of its measures. The **overall score** is a weighted average: profitability 25%, growth 20%, financial health 20%, valuation 20%, momentum 15%.
5. If there is not enough reliable data for a pillar, it is left blank rather than guessed. If fewer than 3 pillars survive, no overall score is given, and if only 3 do, you are told the score is low-confidence.

**Banks, insurers and lenders are treated differently.** Their "debt" is customers' deposits and that is their business, so debt ratios, EBITDA and cash flow would be nonsense for them. They are judged on profit margin, return on equity/assets, growth, valuation and momentum only.

---

## 5. The warning lights (this is the most important part)

Percentages can lie. A machine that only ranks numbers can be fooled by numbers that are *technically* good but *actually* bad. So the system also checks for traps:

| Warning | Plain meaning | Real example |
|---|---|---|
| **Negative equity** | The company owes more than it owns. Ratios like ROE look "good" by accident: a loss divided by a negative number is positive! | Vodafone Idea: equity about -Rs 358 billion |
| **Earnings spike** | Profit more than doubled although sales barely moved. Often a one-time gain (selling an asset, a tax refund, a debt write-off) or a rebound from a terrible year. It may not repeat, so profit-based scores are set aside. | Vodafone Idea's profit swung from a Rs 274bn loss to a Rs 345bn gain on 3% more sales |
| **High debt** | Debt above 3x equity or above 4x yearly EBITDA. Power and airline companies often carry this because their plants and planes are expensive. | Adani Green, JSW Energy, IndiGo |
| **Weak interest cover** | Profit barely covers loan interest. | IndiGo, Adani Green |
| **Loss-making** | It lost money last year. | |
| **Burning cash** | It spent more cash than it earned last year (may be fine for a company that is investing to grow, but check). | |

**Rule of thumb:** a high score with a warning deserves *more* scrutiny than a medium score without one.

---

## 6. A worked example

**Vodafone Idea (IDEA):** on the raw ratios it first scored 70.9/100, "strong". Why? Its owners' equity is negative, so its return on equity looked positive; its huge profit jump made growth and valuation look wonderful; a negative debt-to-equity number was read as "very little debt". All three are illusions: the company owes about as much as it owns and had lost money for years. After the safeguards it scores **38/100**, the profit-based pillars are excluded, and the report says why. The lesson: *good software does not just calculate; it checks whether the calculation makes sense.*

**Hindustan Aeronautics (HAL):** scores about 64/100 ("above average"). It is better than roughly three quarters of industrial peers on financial health, profitability and valuation, and has no warnings: an example of a well-rounded score. (Exact figures change as prices and accounts update.)

---

## 7. What this project cannot tell you

- **The past is not the future.** Scores describe what already happened.
- **Data is imperfect.** It comes free from Yahoo Finance: only about 4 years of accounts, occasional gaps, and share counts for older years may be approximated.
- **Only annual accounts.** Recent quarters are not yet included, so a company that changed direction in the last few months may not show it.
- **No news, management quality, competition or regulation** are measured.
- **Scores are relative.** 90 out of 100 means "top of a group", not "safe".
- **This is not financial advice.** Consult a licensed adviser before investing real money.

---

## 8. Quick glossary

| Term | Meaning |
|---|---|
| Share / stock | A small slice of ownership in a company |
| Market cap | What the whole company is worth on the stock market |
| Sector | A group of similar businesses (banks, IT, pharma...) |
| Margin | Profit per rupee of sales |
| ROE | Yearly profit per rupee of owners' money |
| Leverage | Using borrowed money |
| Free cash flow | Cash left over after keeping the business running |
| P/E | Price you pay per rupee of yearly profit |
| Volatility | How wildly the price jumps around |
| Drawdown | Fall from a peak to a low |
| Percentile | Your rank as a percentage of the group |
| One-off | A gain or loss that will not repeat |

---

## 9. How to use the tools

- **Dashboard** (`streamlit run app/dashboard.py`):
  - *Find stocks for me* - answer a few plain questions (company size, how expensive, how profitable, how much debt) or pick a ready-made idea such as "Steady giants". If nothing matches, it tells you which filter is too strict.
  - *Explore industries* - pick a sector and industry to see everyone in it, ranked.
  - *Company report* - price, 52-week range, the three yearly statements in Rs crore, ratios over time, peers, and a traffic-light health check (green = good, yellow = average, red = weak).
  - *Compare two companies* - side by side with a plain-English verdict.
  - *Learn the basics* - this guide and a searchable glossary.
- **API** (`uvicorn src.api.main:app`, open `/docs`): the same data for other programs.
- **One company from the terminal:** `python scripts/show_insight.py TCS.NS`.
- **Daily update:** `python scripts/run_pipeline.py daily` (or `scripts/run_daily.bat` in Windows Task Scheduler).
