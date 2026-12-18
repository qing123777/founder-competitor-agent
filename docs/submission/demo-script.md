# Demo Video Script

The video is 2 minutes 54 seconds long and shows one complete run on the live app, including the human checkpoint.
English captions show the same words as the voice.

| Start | Finish by | Say this | On screen |
|---|---|---|---|
| 0:00.5 | 0:05.3 | This is Scout. It finds what your competitors charge, and checks every price. | Start page |
| 0:05.8 | 0:08.6 | I describe my product, in one sentence. | Types the product |
| 0:10.8 | 0:14.3 | Scout searches the web, and checks that each link works. | Search steps tick by (12x) |
| 0:14.9 | 0:20.2 | Here are the three closest matches. The ticks show what each one shares with my product. | Blue box on the ticks |
| 0:20.8 | 0:25.0 | Now Scout stops and waits for me. This is the human-in-the-loop. | Blue box on Confirm competitors |
| 0:25.2 | 0:29.7 | I can ask for more candidates, because I decide who my competitors are. | Clicks More candidates |
| 0:30.5 | 0:33.8 | I know this market. So I take out Anutt AI, | Clicks replace on Anutt AI |
| 0:34.3 | 0:37.3 | and put in Gorgias, with its pricing page. | Types Gorgias and its link |
| 0:41.1 | 0:43.9 | Nothing gets priced, until I confirm. | Moves to Confirm competitors, then clicks |
| 0:45.6 | 0:49.6 | These are my three. Closer to the centre means more in common. | Large map, blue box |
| 0:51.4 | 0:55.2 | Now two agents work, so nobody marks their own homework. | Agents at work (45x) |
| 0:56.0 | 1:01.5 | The main agent is the researcher. It reads each pricing page, and collects the facts. | Replay, blue box on Finds facts |
| 1:01.8 | 1:08.0 | The evaluator agent is the checker. It compares every fact with the saved page, and labels it. | Replay, blue box on Checks each one |
| 1:08.2 | 1:12.3 | If another source disagrees, it sends the fact back for a second look. | Blue box on the sent back arrow |
| 1:12.6 | 1:14.7 | Here is the market at a glance. | At a glance |
| 1:15.1 | 1:18.8 | The lowest monthly plan is $40, from Gorgias. | Mouse on $40 |
| 1:19.3 | 1:21.8 | And this line shows where each plan sits. | Mouse along the price line |
| 1:23.4 | 1:27.3 | Every plan sits side by side, and I can copy the table. | Price table, then Copy table |
| 1:27.7 | 1:30.2 | But don't just trust it. Click a number, | Clicks number 15 |
| 1:30.9 | 1:33.7 | and Scout shows the exact words on the page. | Panel with the highlighted words |
| 1:36.7 | 1:39.6 | The link opens the real pricing page. | Clicks the link, Gorgias page opens |
| 1:43.0 | 1:45.3 | $40. It matches. | Mouse on $40 |
| 1:48.6 | 1:52.4 | In this run, 19 of 23 prices are verified. | Blue box on 19 of 23 |
| 1:53.0 | 1:57.2 | When Scout can't prove a price, it says unknown, instead of guessing. | Blue box on the unknown label |
| 1:58.5 | 2:03.9 | And conflicting means two good sources disagree. Scout shows both, and I choose. | Blue box on the conflicting label |
| 2:04.5 | 2:08.7 | Scout respects websites, too. It follows robots.txt. | Another run: Links we could not check |
| 2:09.1 | 2:13.9 | And Tidio's terms ban scraping. So Scout didn't read it, and told me why. | Blue box on the Tidio reason |
| 2:16.4 | 2:20.6 | I can ask follow-up questions, too. What price should I charge? | Types the question |
| 2:24.2 | 2:27.1 | Scout won't say. That decision is mine. | Blue box on the answer |
| 2:27.8 | 2:32.1 | But ask about the facts, and it answers. Does Hay.chat charge per seat? | Types the question, answer arrives (4x) |
| 2:32.6 | 2:36.2 | No. And the answer comes with its source, so I can check it. | Answer, then clicks its number |
| 2:37.9 | 2:40.6 | Scout took about four minutes to search and check. | Time chart |
| 2:40.9 | 2:46.5 | Add the time to read it all, and we estimate 15 minutes, instead of an hour by hand. | Time chart |
| 2:47.1 | 2:52.3 | It runs on free AI plans, with no sign-up. Try Scout today. | Scout name and link |

## How it was made

- Sped-up parts are labelled on screen. Scout's own work in this run took 4 minutes 16 seconds.
- The choosing step was recorded again after a layout change (the map moved to the left), using the same run's data.
- The Tidio example comes from another run, and says so on screen.
- This run had no conflicting prices, so the "conflicting" label is explained, not shown on a result.
- The 60 and 15 minute totals are estimates: see `docs/submission/time-saved-report.md`.
- The voice is Kokoro-82M, an open-weight model: see `docs/submission/ai-disclosure.md`.
