# Detailed script: slides 8 to 13

Proof, the three business impact slides, the gaps in our work, and the close.

**Time:** 2 minutes 30 seconds in total (from 2:30 to 5:00 in the talk).
**Who:** Speaker 2 does slide 8. Speaker 3 does slides 9 to 13.

**How to say it:**
- Talk to the judges like you are talking to a friend. Look at them, not at the screen.
- Say every big number slowly, then **stop for one second**. Let it land.
- **[point]** means point at that part of the slide.
- **[pause]** means stop for one second.
- Words in **bold** are the ones to say a little stronger.

---

## Slide 8: Proof it works (2:30 – 2:45, about 15 seconds)

*Goal: show quickly that it really works, then move on to money.*

> Before we talk about money, a quick proof that it works.
>
> **[point: 5 / 5]** The brief gave us five test situations. We pass **all five**.
>
> **[point: 1.00]** When our system says "this is a leak", it is right. Our precision is **1.00**.
>
> **[point: 0%]** Fifty people used it at the same time. **Zero errors.**
>
> **[point: bottom row]** It never called a billing mistake a leak. And if the database breaks, it keeps working in a safe mode.
>
> So it works. **[pause]** Now, why should a water company care?

---

## Slide 9: Business impact 1, water and money (2:45 – 3:30, about 45 seconds)

*Goal: make the judges feel the loss. Use pictures they can imagine.*

> This is the most important part.
>
> **[point: 186.6]** Tonight, in just the two leaks at the top of our list, the city is losing **186.6 thousand litres of water a day**. **[pause]**
>
> That is not a guess. This number comes **from our live system**.
>
> Let me make it simple. Think of a one-litre water bottle. That is about **1 lakh 87 thousand bottles of clean water, every single day**, going into the ground.
>
> **[point: 1.87 lakh]** That is enough water for about **1,200 people** for a whole day.
>
> **[point: Tk 10 lakh]** And it is money. With an example price of 15 taka for 1,000 litres, this is about **10 lakh taka a year**. **[pause]** From only **two** areas. A city has many more.
>
> **[point: 0 days]** Our system spots a leak **from the day it starts**. Every day we find a leak earlier, we save another 186 thousand litres.

---

## Slide 10: Business impact 2, crew time (3:30 – 4:05, about 35 seconds)

*Goal: show that crews are the real cost, and we stop wasting them.*

> Water is one cost. The second cost is **people's time**.
>
> Imagine you have **one car** and **two trips** tonight. If one trip goes the wrong way, **half your night is gone**.
>
> **[point: 50%]** That is exactly the situation in the data. One free night crew, two jobs. **One wrong trip wastes 50 percent of the night.**
>
> Our system stops those wrong trips.
>
> **[point: first 0]** Ten copies of one viral post came in. We sent **zero** crews there. The crew stayed on the real leaks.
>
> **[point: second 0]** When the problem was only a billing mistake, we did **not** send diggers. We sent it to the **meter audit team**. **Zero** wasted digs.
>
> **[point: 13]** And one leak report had been sitting open for **13 days**. Our system moved it up the list, so it gets fixed now.

---

## Slide 11: Business impact 3, why it matters (4:05 – 4:35, about 30 seconds)

*Goal: show the problem is huge, and that our tool is easy and cheap to start using.*

> Now the big picture.
>
> **[point: US$39 bn]** Around the world, water companies lose about **39 billion dollars every year**. This is water they clean and pump, and **nobody ever pays for it**. This is a World Bank estimate.
>
> And our tool is **easy to start using**.
>
> **[point: Low cost]** It is **cheap**. A normal computer, one command, no expensive GPU.
>
> **[point: Audit-ready]** It is **traceable**. A manager can always ask "who decided this, and why?" and get an answer.
>
> **[point: bottom two boxes]** It reads complaints in **Bangla**, and it can **grow** to cover the whole city.

---

## Slide 12: Gaps in our work (4:35 – 4:50, about 15 seconds)

*Goal: be honest. Judges trust a team that knows its own limits. Say it calmly, not like an apology.*

> We also want to be honest about what our work **cannot do yet**.
>
> **[point: Test data only]** We only had **test data**. So the next step is a pilot in one real area.
>
> **[point: Money is an example]** The money uses an **example price**. A water company would put in its real price.
>
> **[point: the last three rows]** We also need a pipe network model, a stronger Bangla reader, and a login. Each one has a **clear next step**.

---

## Slide 13: Close (4:50 – 5:00, about 10 seconds)

*Goal: one clear sentence the judges remember. Then smile and stop.*

> So, in one line: **[pause]**
>
> **We find leaks faster, and we send crews to the right place.**
>
> Thank you. **[pause]** We are happy to answer your questions.

*Smile. Stop talking. Wait for questions.*

*If you have a few extra seconds before "Thank you", point at the four bullets and add:* "It finds leaks early, saves crew time, tells you when it is not sure, and always lets a person decide."

---

## If a judge asks about these slides

Short, simple answers. Say the first sentence, then stop unless they want more.

- **"Is 186.6 thousand litres real?"**
  Yes. Our system compares each area with its own normal level. Mohammadpur is 36.6 and Mirpur-10 is 150 thousand litres a day above normal.

- **"Is 10 lakh taka real?"**
  It is an example. We used 15 taka per 1,000 litres. A water company can put in its own real price, and the system works the same way.

- **"Why is crew time so important?"**
  Because crews are few and the city is big. A wrong trip means a real leak keeps running all night.

- **"How much does it cost to run?"**
  Very little. It runs on a normal computer with free, open-source tools. The AI writing button is optional and only runs when someone clicks it.

- **"What if the system is wrong?"**
  It never acts alone. It only suggests. When it is not sure, it says so, and a person checks first.

- **"What is your biggest limitation?"**
  We only had test data. The first real step is a pilot in one zone, with real meter data.

- **"Can a real water company use this?"**
  Yes, as a start. Today it uses the organisers' test data. With real meter data, the same steps work: rank, explain, review, act.

- **"What AI models did you use?"**
  CUSUM and an Isolation Forest to find leaks in the night flow, and TF-IDF to group copied complaints. Claude Haiku is optional. It only rewrites the text, and we check every number.
