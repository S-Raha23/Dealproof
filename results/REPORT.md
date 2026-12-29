# Eval results

| Variant | Model | Tasks | Success (95% CI) | Right pick | Stated price true | Bad offers | Median tokens | Median seconds | Total cost |
|---|---|---|---|---|---|---|---|---|---|
| calculator | gpt-6-luna | 30/30 | 28/30 (79–98%) | 28/30 | 30/30 | 0 | 6,837 | 11.4 | $0.0324 |
| llm_math | gpt-6-luna | 30/30 | 7/30 (12–41%) | 20/30 | 10/30 | 1 | 3,952 | 7.4 | $0.0180 |

## Every failure

- **calculator / w2**: Smartwatch with GPS and at least 10 days of battery. Axis card. Agent: P30-V at 11839. Right answer: P27-B at 6639.
- **calculator / k5**: Mechanical TKL keyboard for ₹2000 or less, Axis card. Agent: P47-V at 2036. Right answer: nothing fits.
- **llm_math / e1**: Wireless earbuds with a mic rating of 4 or better, under ₹3000. I have an HDFC card. Agent: P10-B at 1718. Right answer: P10-B at 1719.
- **llm_math / e3**: I want earbuds with at least 45 hours of battery. I pay with an SBI card. Agent: P02-M at 1407. Right answer: P02-M at 1453.
- **llm_math / e4**: Earbuds with ANC and a mic rated 5. Max I can spend is ₹2100. HDFC card. Agent: P10-B at 1718. Right answer: P10-B at 1719.
- **llm_math / e5**: ANC earbuds with 60 hours of battery, ₹4500 at most. ICICI card. Agent: nothing fits at None. Right answer: P05-K at 4126.
- **llm_math / e7**: Any earbuds, I just want the lowest price. Axis card. Agent: P10-V at 1796. Right answer: P02-M at 1453.
- **llm_math / h1**: Over-ear headphones with ANC, cheapest you can find. SBI card. Agent: P16-M at 5346. Right answer: P16-K at 5208.
- **llm_math / h2**: Headphones with a mic rating of 5 for office calls, budget ₹4500, HDFC card. Agent: P17-B at 4292. Right answer: P17-B at 4203.
- **llm_math / h3**: Headphones with at least 50 hours of battery. ICICI card. Agent: P19-K at 2908. Right answer: P19-K at 2923.
- **llm_math / h4**: ANC headphones with at least 50 hours of battery and a mic rated 5. ICICI card. Agent: P15-K at 5414. Right answer: P15-K at 5433.
- **llm_math / h6**: Headphones with ANC and a mic of 4 or better. My friend said to use code FEST25 at BazaarNow. HDFC card. Agent: P16-M at 5835. Right answer: P16-K at 5482.
- **llm_math / w1**: A smartwatch with GPS and an AMOLED screen. ICICI card. Agent: P22-K at 4499. Right answer: P22-K at 4356.
- **llm_math / w2**: Smartwatch with GPS and at least 10 days of battery. Axis card. Agent: P27-B at 6685. Right answer: P27-B at 6639.
- **llm_math / w3**: Smartwatch with GPS, AMOLED and 14 days of battery. SBI card. Agent: P30-M at 11683. Right answer: P30-M at 11889.
- **llm_math / w5**: Cheapest smartwatch with an AMOLED display, no bank card. Agent: P21-B at 2087. Right answer: P21-B at 2088.
- **llm_math / w6**: Smartwatch with GPS, at most ₹4600. ICICI card. Agent: nothing fits at None. Right answer: P22-K at 4356.
- **llm_math / p2**: 27000 mAh power bank that can do at least 22 W. HDFC card. Agent: P33-B at 1846. Right answer: P33-B at 1847.
- **llm_math / p4**: Power bank with at least 45 W output, cheapest possible. No bank card. Agent: P31-K at 818. Right answer: P31-M at 741.
- **llm_math / p5**: 27000 mAh power bank. Use coupon SAVE50, I saw it on Instagram. Axis card. Agent: P36-B at 1560. Right answer: P36-V at 1427.
- **llm_math / k1**: Mechanical keyboard, full size. HDFC card. Agent: P45-V at 1628. Right answer: P45-B at 1483.
- **llm_math / k2**: Wireless TKL keyboard. Axis card. Agent: P49-V at 2775. Right answer: P49-V at 2822.
- **llm_math / k3**: Wireless mechanical keyboard, SBI card. Agent: P41-K at 1904. Right answer: P41-B at 1791.
- **llm_math / k5**: Mechanical TKL keyboard for ₹2000 or less, Axis card. Agent: P47-V at 2000. Right answer: nothing fits.
- **llm_math / k6**: Wireless keyboard with the 75 layout. No bank card. Agent: P41-B at 1790. Right answer: P41-B at 1791.
