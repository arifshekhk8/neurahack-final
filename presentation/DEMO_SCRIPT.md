# Demo script: 5 minutes, 13 slides

Team Token Effort · NeuraHack 2026 Final

**How to present:** open `TokenEffort_slides.pptx` (or the PDF) and press the right arrow for the next slide. `slides.html` in Chrome also works: press **F** for full screen.

**Who speaks:** a suggested split. Change it if you like.
- Speaker 1: slides 1–5 (problem, solution, how it works)
- Speaker 2: slides 6–8 (AI impact, rules, proof)
- Speaker 3: slides 9–13 (business impact, the most important part, then gaps and close)

Speak slowly. Short sentences. **[point]** means point at the screen.

---

## 1. Title (0:00 – 0:15)

> Good evening, everyone. We are Team Token Effort.
> We built a command platform that tells a water utility **where to send its crews first** to stop water loss.

## 2. The problem (0:15 – 0:40)

> Every night, a city loses water through leaks.
> The utility has many signals, but they often lie.
> A billing mistake looks like a leak. Sensors stop working. One viral post gets copied many times.
> And tonight there is only one free crew. One wrong trip wastes half the night.
> So water and money leak away while crews chase false alarms.

## 3. Our solution (0:40 – 1:00)

> Our solution is one console. This is our real system. **[point]**
> It ranks every area. Number one is Mohammadpur: night flow is 17 percent above normal.
> It shows the evidence for each area, and it plans tonight's crew.
> A person confirms every job.

## 4. Work procedure, part 1 (1:00 – 1:20)

> How it works, in four steps.
> We read the data and reject bad rows.
> Four AI checks look at night flow, pressure, citizen reports and impact.
> Fusion rules combine them into a priority and a confidence score.
> Then people decide.

## 5. Work procedure, part 2 (1:20 – 1:40)

> Here is a case moving through our system. These are real screens.
> One: rank. Two: explain what is happening and what we are not sure about.
> Three: the control room reviews the unsure cases. **[point]**
> Four: a crew is assigned, and the outcome is recorded. Every step has a name and a time.

## 6. AI impact (1:40 – 2:05)

> What changes with our AI?
> A viral complaint flood: ten posts become three complaints. The crew stays on the real leaks.
> A billing mistake: zero false leak calls.
> A slow, hidden leak: all ten leaks found, from day one.
> A sensor goes quiet: confidence goes down, and a person checks first.

## 7. Rules for the AI (2:05 – 2:30)

> Clear rules tell the AI when to slow down. **[point: R1]**
> Many reports but flat meters: verify first, no crew.
> Old sensor data: confidence is capped.
> And our guardrails: the system suggests, but it never acts. A person always decides.

## 8. Proof it works (2:30 – 2:45)

> All five scenarios pass. Leak precision is 1.00.
> Zero errors with 50 users, and 134 automated tests.

## 9. Business impact 1: water and money (2:45 – 3:30)

> Now the most important part: **business impact**.
> Tonight, the two leaks we ranked first are losing **186.6 kilolitres a day** above normal. This number comes from our live system.
> That is about 1.87 lakh litres a day. Enough water for about 1,200 people.
> At an example tariff of 15 taka per 1,000 litres, that is about **10 lakh taka a year**, from just two areas.
> We flag leaks from the day they start. Every day earlier saves 186.6 kilolitres.

## 10. Business impact 2: crew time (3:30 – 4:05)

> Crew time is expensive. Tonight there is one crew for two jobs.
> So one wrong trip wastes **50 percent** of tonight's capacity.
> With our system: zero trips wasted on a viral flood.
> Zero digs for billing mistakes. Those go to the meter audit team instead.
> Crews listen before they dig. And old leak reports, one open for 13 days, move up the list.

## 11. Business impact 3: why it matters (4:05 – 4:35)

> Why does this matter? Worldwide, utilities lose about **39 billion dollars a year** to water they never get paid for. That is a World Bank estimate.
> Our platform is cheap to start: a normal computer, one command, open-source tools.
> It is audit-ready: every decision has a name, a time and an outcome.
> It gives citizens better service, in Bangla.
> And it can grow to cover the whole city.

## 12. Gaps in our work (4:35 – 4:50)

> We are honest about our limits. We only had test data, the money uses an example price, and there is no login yet.
> Each one has a clear next step, starting with a pilot in one real area.

## 13. Close (4:50 – 5:00)

> In one line: we find leaks faster, and we send crews to the right place.
> Thank you. We are happy to take questions.

---

## If the judges ask for a live demo (about 1 minute)

The app is running on the laptop at **http://localhost:8501** (or start it with `docker compose up --build`).

1. **Practice scenarios** tab → **Reset to the start**.
2. **Run scenario B** → **Priorities**. Say: "Dhanmondi has low confidence and needs a human check. The crew stays on the real leaks."
3. Click **Open** on Dhanmondi. Show the three boxes and the **Alerts (Bangla / Banglish)** tab.
4. **Practice scenarios** → **Reset to the start** → **Run scenario C** → **Priorities**. Say: "The top bar is amber. Confidence dropped only where the data is late."

## Short answers to likely questions

- **Where does 186.6 kL/day come from?** Our system compares each area's water loss with its own normal. Mohammadpur is 36.6 and Mirpur-10 is 150.0 kL/day above normal.
- **Is the 10 lakh taka real?** It is an example. We used 15 taka per 1,000 litres. The utility can put in its real tariff and real production cost.
- **What if the AI makes a mistake?** AI only suggests. Unsure cases need a human check. The optional AI wording is number-checked.
- **What data did you use?** Only the organisers' synthetic data pack, plus synthetic history we generated. No real personal data.
- **Does it need a GPU or internet?** No GPU. It runs on a normal CPU. Only the optional AI button and the map background need internet.
- **How do you know it works?** 134 automated tests, all five scenarios pass, and a separate validation set with precision 1.00 and recall 0.97.
