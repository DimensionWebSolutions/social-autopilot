# Week of 2027-01-03: 14 posts

Planned in **ai** mode. Status: 14 ready

Pillar weights used: education 0.35, proof 0.25, product 0.30, relatable 0.10

![contact sheet](contact-sheet.jpg)

## Proposed fact changes (not applied)

- add `pricing.projects`: Hobby covers 1 project, Starter 3, Builder 10 and Studio 30. (The pricing page states a project limit for each plan, and the current plan fact gives only Hobby's.)
- add `pricing.launchpass`: A Launch pass is $15 once (₹799 in India) for Builder for 30 days, then back to Hobby. It doesn't renew. (This one-time purchase option is on the pricing page but missing from the list.)
- add `pricing.launchforme`: Launch it for me is $299 flat (₹24,999 in India): Launchpad fixes what must be fixed and takes your app live on accounts you own. Bigger apps get a separate quote, agreed with you first. (This paid service and its flat price are on the pricing page but missing from the list.)
- add `pricing.refundterms`: Your first payment on a plan, or a Launch pass, is refundable in full within 14 days, as long as nothing has been deployed with it since you paid. (These are the standard refund terms. The current refund fact covers only payments made before 1 February 2027.)
- add `pricing.cancel`: You can cancel any time from Billing. You go back to Hobby and all your apps keep running, but you can't add another until you're within one project or on a paid plan. (The pricing page says what happens on cancelling, including the limit on adding projects, which the list doesn't cover.)
- add `monitor.watch`: Launchpad can watch an app that's already live, using its address and GitHub repository: it checks the app every 5 minutes, sends alerts by email, Slack or Discord when it stops answering, and scans its code after every push. Nothing about the app changes. (This is a major feature of the 21 December release, and the current release fact mentions it only in passing.)
- add `monitor.expiry`: Launchpad warns you 30 and 14 days before your app's certificate or domain runs out. (The changelog states these expiry alerts, and the list doesn't include them.)
- add `security.fixprs`: Every plan includes fix pull requests for vulnerable packages. Turn them on for a project, and Launchpad opens a pull request when you ask. It never merges: you review it. (The pricing page lists this feature on every plan, and it is missing from the list.)
- add `study.median`: The median launch score was 80/100 across all 222 apps: 70/100 for Lovable (94 apps) and 85/100 for v0 (116 apps). (The median score is a headline figure of the study and is missing from the list.)

## Posts

### 01 · Sun 03 Jan, 10:00 · carousel · education

**3 email records to check before you launch**  
Status: ready · written by: ai · facts: check.flags, check.fixes, check.free

```
Launching an app that sends email? Add three names to your pre-launch list. 📋

Open your DNS setup and look for:

• SPF
• DKIM
• DMARC

Found all three? Tick them off. Can't find one? Write down which, so you know what to fix.

You don't have to spot the gaps by eye. The Launchpad launch check flags missing SPF, DKIM and DMARC records. Every finding comes with a fix, plus one request to paste into the AI tool that built your app.

Save this post so the list is handy on launch day.

Free launch check: link in bio

#emailsetup #dns #spf #dkim #dmarc #lovable #boltnew #buildinpublic #vibecoding #aicoding #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 02 · Sun 03 Jan, 20:30 · reel · product

**Check your app without uploading a thing**  
Status: ready · written by: ai · facts: check.cli, check.free, check.speed

```
Want to check your app before launch, but don't want to upload your code anywhere? You don't have to.

Open a terminal and type:
npx @axonscape/launchpad launch-check

The launch check runs on your own computer and uploads nothing. Give it about 30 seconds, then you'll see your findings. 💻

It's free, and there's no account to create. Just one command, whenever you're ready to run it.

Building with Lovable, Bolt, v0, Cursor or Claude Code? Save this for launch day, so the command is handy when you need it.

Free launch check: link in bio

#vibecoding #lovable #cursor #claudecode #boltnew #appsecurity #webdev #aicoding #buildinpublic #indiehacker #solofounder #sideproject #appdevelopment
```

### 03 · Mon 04 Jan, 10:00 · single · proof

**Only 21% were launch-ready**  
Status: ready · written by: ai · facts: study.ready, study.method, study.caveat, check.free

```
We checked 222 public AI-built apps. 21% were launch-ready, scoring 90 or more. 📊

Here's how we did it. On 19 December 2026, we ran Launchpad's launch check on 222 public AI-built apps, all updated since 20 October 2026.

Two things to keep in mind. A public repo isn't always a launched app, so some of these may never have been meant to go live. And the check reads code only, so it can't see settings made in a dashboard.

So treat the number as a snapshot of public code, not a grade for everyone building with AI tools.

Now your turn. What score would you expect your app to get? Drop your guess in the comments, then see how close you were. 👇

Free launch check: link in bio

#aibuiltapps #vibecoding #lovable #cursor #claudecode #launchday #indiehackers #aicoding #buildinpublic #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 04 · Mon 04 Jan, 20:30 · single · education

**Is your AI API key in your browser code?**  
Status: ready · written by: ai · facts: check.flags, check.fixes, check.free

```
Quick question: do you know where your AI API key lives? 🔑

If you built your app with an AI tool, you may not have read every line it wrote. So look for something like this in your browser code:

const apiKey = "sk-FAKE-KEY"

Ours is made up. If yours is real, it's worth fixing before you launch.

The launch check flags AI API keys in browser code, so you don't have to hunt for them by hand.

Every finding comes with a fix. You also get one request to paste into the AI tool that built your app, so you don't have to work out how to word it.

Free launch check: link in bio

#apikeys #appsecurity #aiapps #vibecoding #lovable #cursor #claudecode #webdev #aicoding #buildinpublic #indiehacker #solofounder #sideproject #appdevelopment
```

### 05 · Tue 05 Jan, 10:00 · carousel · proof

**Lovable 39%, v0 5%: how to read these numbers**  
Status: ready · written by: ai · facts: study.bytool, study.mustfix, study.method, study.caveat

```
Lovable 39%, v0 5%. Those are the shares of apps in each group with something to fix before launch. 📊

Please don't read them as a ranking. Across all the apps we checked, the figure was 22%.

How we got there: on 19 December 2026, Launchpad ran its launch check on 222 public AI-built apps, all updated since 20 October 2026.

What the numbers can't tell you:

• Bolt's sample was too small to compare
• A public repo isn't always a launched app
• The check reads code only, so settings made in a dashboard aren't seen

The study doesn't say why the groups differ, so we won't guess. It also can't tell you about your own app. For that, check your own code.

Free launch check: link in bio

#lovable #v0 #boltnew #aiapps #buildinpublic #webdev #saas #vibecoding #aicoding #indiehacker #solofounder #sideproject #appdevelopment
```

### 06 · Tue 05 Jan, 20:30 · single · product

**You pushed to production. The scan is already on it.**  
Status: ready · written by: ai · facts: check.scans, check.free

```
You import your project. A security scan runs. Good start.

Then you keep building. A new feature on Tuesday, a quick fix on Thursday, a prompt that touched more files than you expected. The code you scanned on day one isn't the code you have now.

So Launchpad doesn't stop at the first import. Every push to your production branch gets a security scan too. 🔁

There's no extra step to remember. Push like you normally do, and the scan runs after it.

Not on Launchpad yet? You can start by checking the app you have today.

Free launch check: link in bio

#appsecurity #securityscan #github #devsecops #aicoding #shipping #saas #vibecoding #buildinpublic #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 07 · Wed 06 Jan, 10:00 · single · proof

**5% had a .env file they must fix**  
Status: ready · written by: ai · facts: study.env, study.method, general.git, check.free

```
Quick one for today: open your repo and look for a file called .env 👀

We ran our launch check on 222 public AI-built apps on 19 December 2026. 5% had a .env file committed that must be fixed. Another 16% had one worth fixing.

So take a minute and look through your own repo. Start with the file list, then check inside the folders too.

Found one with a real key in it? Deleting the key from your code isn't enough. Git keeps history, so it can still be found in earlier commits. Revoke the key and replace it.

No .env in there? Nice, one less thing on your launch list.

Free launch check: link in bio

#envfile #github #git #appsecurity #lovable #cursor #claudecode #vibecoding #aicoding #buildinpublic #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 08 · Wed 06 Jan, 20:30 · carousel · education

**What a code check can't see**  
Status: ready · written by: ai · facts: study.caveat, check.flags, general.case

```
A code check is useful. It just can't see everything. 👀

Our launch check reads code only. So it can flag things like:

• Secret keys committed to your repo
• AI API keys sitting in browser code
• Capital letters in file names that break builds

That last one is sneaky. Mac and Windows ignore capitals in file names, but Linux build servers don't. So it can work on your laptop and still fail to build.

What it doesn't see: settings you made in a provider's dashboard. If a setting isn't in your code, the check can't tell you whether it's right.

So do both. Run the check on your code, then open each provider dashboard and review the settings yourself.

Free launch check: link in bio

#lovable #boltnew #v0 #cursor #claudecode #appsecurity #webdev #saas #vibecoding #aicoding #buildinpublic #indiehacker #solofounder #sideproject #appdevelopment
```

### 09 · Thu 07 Jan, 10:00 · reel · education

**The variable you forgot to add to production**  
Status: ready · written by: ai · facts: check.flags, check.fixes, check.free

```
Sign-in works. Mobile layout looks good. Then you reach "production environment variables" on your launch list, and you stop. Did you add them all? 🤔

The launch check looks for this one. If a production environment variable is missing, it flags it, so you can sort it out before you share the link.

You don't have to work out the next step alone, either. Every finding comes with a fix, plus one request to paste into the AI tool that built your app.

Save this for launch day. No account needed when you're ready to check.

Free launch check: link in bio

#lovable #boltnew #cursor #claudecode #vibecoding #webdev #environmentvariables #aicoding #buildinpublic #indiehacker #solofounder #sideproject #appdevelopment
```

### 10 · Thu 07 Jan, 20:30 · single · proof

**7% had tables without Row Level Security**  
Status: ready · written by: ai · facts: study.rls, study.method, study.caveat, check.free

```
7% of the AI-built apps we checked had tables without Row Level Security. 🔓

That's from our study on 19 December 2026. We ran our launch check on 222 public AI-built apps, all updated since 20 October 2026.

Two honest caveats. A public repo isn't always a launched app. And the check reads code only, so settings made in a dashboard aren't seen. Some of those tables may be covered in a place we couldn't look.

That's why it's worth confirming yours directly. Open your database dashboard, go through your tables one by one, and make sure Row Level Security is on for each. Don't stop at the first few.

Want to see what your code shows? Free launch check: link in bio

#rowlevelsecurity #supabase #postgres #database #appsecurity #lovable #cursor #vibecoding #aicoding #buildinpublic #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 11 · Fri 08 Jan, 10:00 · carousel · product

**8 launch pieces, connected for you**  
Status: ready · written by: ai · facts: deploy.services, deploy.eight, deploy.nomarkup

```
Your AI tool built the app. Going live takes a few more pieces. 🧩

Eight of them, to be exact:

• Hosting
• Database
• Sign-in
• Email
• Storage
• Bot protection
• DNS
• SSL

You could stitch those together yourself. Or Launchpad can set them up and connect them for you.

Two things we care about here:

The accounts are yours. Everything is set up on accounts you own.

The bills are yours too. Providers charge you directly at their own prices, and Launchpad adds no markup.

Save this list for your next launch.

Want to see where your app stands first? Free launch check: link in bio

#lovable #boltnew #v0 #cursor #claudecode #deployment #saas #vibecoding #aicoding #buildinpublic #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 12 · Fri 08 Jan, 20:30 · single · education

**Before you give an AI agent access, ask 2 things**  
Status: ready · written by: ai · facts: security.mcp, check.free

```
Connecting an AI agent to your tools is handy. Before you do, ask two quick questions. 🔑

1. Can it read my secret values?
An agent often needs to know that a variable exists. That doesn't mean it needs to see what's inside.

2. Can it delete anything?
Look at the list of tools it gets. If there's a delete tool in there, decide if you're happy with that first.

Here's how we answered both for Launchpad's MCP connection. Agents see variable names, not values. And they have no tool that deletes anything.

Ask the same two things about any connection you set up. If the answer isn't clear, check the docs before you say yes.

Free launch check: link in bio

#mcp #aiagents #claudecode #cursor #appsecurity #buildwithai #developertools #vibecoding #aicoding #buildinpublic #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 13 · Sat 09 Jan, 10:00 · single · relatable

**"One more prompt, then I'll launch"**  
Status: ready · written by: ai · facts: check.speed, check.free

```
Nine pm: one more prompt, then I'll launch.
Eleven pm: okay, one more prompt, then I'll launch.
Two am: you know how this goes. 😅

We've all been there. The button is almost the right shade. The spacing is almost right. And the app is still sitting on your laptop.

So here's a gentle swap for tonight. Before the next prompt, run a launch check. It takes about 30 seconds, it's free, and you don't need an account.

Then fix what matters, or go to bed. Both are good choices.

Tag the friend who's been "one prompt away" all week. They'll know why. 💬

Free launch check: link in bio

#vibecoding #buildinpublic #indiehackers #sideproject #lovable #cursor #developerhumor #aicoding #indiehacker #solofounder #webdev #appdevelopment
```

### 14 · Sat 09 Jan, 20:30 · single · product

**Your first project is free**  
Status: ready · written by: ai · facts: pricing.plans, pricing.refund, check.free

```
Your first project on Launchpad is free. 👋

That's the Hobby plan: one project, no monthly price. If you need a bigger plan, here's what each one costs:

Starter: $6 a month
Builder: $15 a month
Studio: $45 a month

Building from India? Starter is ₹299, Builder is ₹799 and Studio is ₹2,499 a month.

Changed your mind after paying? Payments made before 1 February 2027 are refundable within 14 days, for any reason.

Not ready to pick a plan? Start by checking the app you've already built. You don't need an account.

Free launch check: link in bio

#saaspricing #indiehackers #buildinpublic #vibecoding #lovable #cursor #claudecode #aicoding #indiehacker #solofounder #sideproject #webdev #appdevelopment
```
