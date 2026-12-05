# Build log

How v1 came together. Feature numbers refer to the [PRD](PRD.md).

## 0. Why build it at all
I can't read my own post, and neither can most expats here. Apps like Lees Simpel and xPlainly already explain Dutch letters, so I didn't want to make one more. What none of them show is how often the AI gets it wrong. That became the focus: measure the mistakes, and stop them before they reach the user.

## 1. First letter, end to end
It worked on the first try. Deadlines and total were right. It also translated *bezwaar* as "complaint" instead of "objection", invented a bank transfer, and took 19 seconds. One letter can't tell me how often that happens, so I stopped adding features and built a test set.

## 2. Thirteen letters, each with a trap
All fictional, because real letters carry BSNs and addresses. Each one is written to catch a specific mistake: deadlines like "binnen 14 dagen", refunds that look like bills, letters where the right answer is "do nothing", a deadline exactly 14 days out, blurry photos.

## 3. Prompts don't stop invented facts
I told the model not to add details. It kept adding them. So the check moved into code (F9): every date, amount, payment method and reference has to be in the letter, and relative deadlines get recalculated.

Then I checked the checker. Six of its first eight flags were wrong (split Dutch verbs, "m3", deadlines quoted in English). I fixed those and separated serious flags from minor ones.

## 4. Picking models
Every combination, all 13 letters, three runs each. What I didn't expect:
- An output limit set too low made the eventual winner score 78%. Fixed, it scored 97%.
- The cheapest model invented details in 28% of answers.
- The most accurate model (99%) needed 35 seconds per letter.
- A model sold as "fast" spent so long reasoning that it often returned nothing.

I went with gpt-oss-120b plus GLM-5.3-Flash: 97%, no invented details in 39 answers, about 9 seconds, under 0.2 cents a letter.

## 5. A Mac app, not a website
A website needs my API key on a server and some way to stop strangers burning the credit. A local Mac app needed neither, and I could use it the same day. The downside is that only I can run it, so the demo is a video instead of a link.

## 6. Real letters
My first real letter came through WhatsApp, and the app read 2025 as 2023. Every deadline would have been two years off. The grounding check couldn't see it, because it checks against what the model read.

With the original photo, almost every model got it right. So the fix was a warning for low-resolution photos (F10), not a different model. A second letter showed that small print in the side column is less reliable than the body text, so reference numbers now say "check against the letter".

## 7. What using it added
Multi-page letters (F8), because appeal periods are usually on the back. Google Calendar, because that's the one I use. And the urgency colour now follows the real deadline, after the model marked a 38-day deadline red.

Total spent: about $1 of the $50 credit, almost all of it on evals.

## Next
- A second, independent reading to cross-check reference numbers
- A private test set of real letters
- PDF upload, and a hosted version others can try
- Faster multi-page reading (two pages take about 35 s)
