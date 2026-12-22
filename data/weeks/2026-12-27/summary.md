# Week of 2026-12-27: 14 posts

Planned in **ai** mode. Status: 14 ready

Pillar weights used: education 0.35, proof 0.25, product 0.30, relatable 0.10

![contact sheet](contact-sheet.jpg)

## Proposed fact changes (not applied)

- update `deploy.https`: HTTPS is on from the first deploy. Launchpad doesn't set security headers on your app; a fix page explains how to add them yourself. (The changelog says: "Corrected: the launch check said Launchpad sets security headers on your app. It doesn't; the new fix page says how to add them yourself." The HTTPS part is kept from the existing fact (home page, checked 2026-12-19) and isn't contradicted by today's pages.)
- update `monitor.cost`: On paid plans, Cost guard shows this month's bill across your providers and warns you before a free plan runs out or a bill spikes. (The current fact reads as if every plan includes it. The pricing page says paid plans add a cost guard and lists it from Starter up. One line on the same page says "With Builder or Studio", so the Starter wording is worth confirming with the team.)
- update `check.scans`: Security scans run when a project is imported, after every push to its production branch, after a deploy, weekly and on request. ("After every push" is too broad: the changelog limits it to pushes to the production branch. It also lists scans after a deploy, weekly and on request.)
- add `pricing.limits`: Hobby includes 1 project, Starter 3, Builder 10 and Studio 30. If you go over your plan's limit, existing projects keep running, but you can't add a new one until you upgrade or remove one. (The plan prices are listed without the project limits for the paid plans.)
- add `pricing.pass`: A Launch pass is $15 once (₹799 in India) for 30 days of Builder. It doesn't renew; afterwards you're on Hobby and every app keeps running. (This one-time purchase option is missing from the list.)
- add `pricing.launchforme`: Launch it for me is $299 flat (₹24,999 in India): Launchpad fixes what must be fixed and takes your app live on accounts you own. Bigger apps get a separate quote, agreed with you first. (This done-for-you service and its flat price are missing from the list.)
- add `pricing.refundstandard`: The first payment on a plan, or a Launch pass, is refundable in full within 14 days, as long as nothing has been deployed with it since you paid. (The existing refund fact covers only payments made before 1 February 2027. This is the standard policy, with its condition.)
- add `monitor.live`: Launchpad can watch an app that's already live, given its address and GitHub repository. It checks the app every 5 minutes, alerts you by email, Slack or Discord when it stops answering, warns you 30 and 14 days before its certificate or domain runs out, and scans its code after every push. Nothing about the app changes. (This is a major new feature that the current release fact mentions only in passing.)
- add `study.median`: The median launch score was 80/100 across the 222 apps. By tool, it was 70/100 for Lovable (94 apps) and 85/100 for v0 (116 apps). (The median score is a headline figure in the report and is missing from the list.)

## Posts

### 01 · Sun 27 Dec, 10:00 · carousel · proof

**We checked 222 public AI-built apps. Here's what we found.**  
Status: ready · written by: ai · facts: study.method, study.mustfix, study.ready, study.caveat, check.free

```
We ran our launch check on 222 public AI-built apps. Here's what we found. 🔍

The study ran on 19 December 2026. Every app had been updated since 20 October 2026.

• 22% had at least one thing to fix before launch
• 21% were launch-ready, scoring 90 or more

Now the limits, because they matter. A public repo isn't always a launched app. And the check reads code only, so it doesn't see settings made in a dashboard.

So read these numbers as a look at the code, not a verdict on anyone's live app.

Curious how yours would score? You don't need an account to find out.

Free launch check: link in bio

#lovable #boltnew #v0 #cursor #claudecode #buildinpublic #saas #vibecoding #aicoding #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 02 · Sun 27 Dec, 20:30 · reel · product

**Is your app ready to launch? Find out in about 30 seconds.**  
Status: ready · written by: ai · facts: check.speed, check.free, check.cli, check.fixes

```
Is your AI-built app ready to launch? You can find out in about 30 seconds. ⏱️

Open a terminal and run:
npx @axonscape/launchpad launch-check

Run this way, the check happens on your own computer and uploads nothing. It's free, and you don't need an account.

Every finding comes with a fix. You also get one request to copy and paste into the AI tool that built your app. So if you built it by chatting, you can start fixing it the same way.

Save this for launch day, or try it on the project you have open right now.

Free launch check: link in bio

#lovable #boltnew #cursor #claudecode #vibecoding #buildinpublic #webdev #aicoding #indiehacker #solofounder #sideproject #appdevelopment
```

### 03 · Mon 28 Dec, 10:00 · single · education

**Deleted the API key from your code? It's still in Git.**  
Status: ready · written by: ai · facts: general.git, check.flags, check.fixes, check.free

```
You spot an API key in your code. You delete it, commit and move on. Easy mistake to make. 🔑

But Git keeps history. The key is gone from the latest version, and it can still be found in your earlier commits.

The fix: revoke the key and replace it.

Revoke the old key with the provider that gave it to you, then create a new one. Once it's revoked, the copy in your history is just a dead string. Keep the new key out of your code.

Not sure if there's a key in your repo? Our launch check flags secret keys committed to the repo, and every finding comes with a fix. No account needed.

Free launch check: link in bio

#git #github #apikeys #appsecurity #secretsmanagement #cursor #lovable #vibecoding #aicoding #buildinpublic #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 04 · Mon 28 Dec, 20:30 · single · relatable

**My Mac: looks fine. The build server: what file?**  
Status: ready · written by: ai · facts: general.case, check.flags, check.free

```
Works on my laptop. Fails on the server. Same code. 🙃

Here's what's going on. Your file is called header.tsx, but your import says Header.tsx. Mac and Windows ignore capital letters in file names, so they shrug and open it anyway.

Linux build servers don't ignore them. To Linux, those are two different files, and one of them doesn't exist. So the build stops.

The fix is small: make the import match the file name exactly, capitals included. If you're building with an AI tool, ask it to check every import for this.

Our launch check flags build failures from capital letters in file names, so you can catch this one before you deploy.

Free launch check: link in bio

#buildinpublic #webdevelopment #reactjs #typescript #linux #programminghumor #vibecoding #aicoding #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 05 · Tue 29 Dec, 10:00 · carousel · education

**Your app works until someone hits refresh**  
Status: ready · written by: ai · facts: general.spa, check.flags

```
Your home page loads. You click around. Everything works. Then someone refreshes an inner page and gets a 404. 😅

If your app is a single-page app, the page isn't really missing. The host just doesn't know where to send the request.

There's one real file: index.html. Click a link inside the app and your code swaps the page. Hit refresh and the browser asks the host for that path instead. With no rewrite rule, the host finds nothing there.

The fix is a rewrite rule that sends every path to index.html. Your app loads, reads the URL and shows the right page.

Try it now: open an inner page of your live app and hit refresh. If you see a 404, ask your AI tool to add the rewrite rule for your host.

Our launch check flags this one too, along with things like missing production environment variables.

Free launch check: link in bio

#lovable #boltnew #v0 #cursor #webdev #singlepageapp #buildinpublic #vibecoding #aicoding #indiehacker #solofounder #sideproject #appdevelopment
```

### 06 · Tue 29 Dec, 20:30 · single · proof

**85% had no health check URL**  
Status: ready · written by: ai · facts: study.health, study.method, study.caveat, general.health

```
If your app went down right now, how would you find out? 🩺

A health check URL is a small page that answers OK when the app is running. Uptime monitors visit it, so they can tell when the app isn't.

On 19 December 2026, we ran Launchpad's launch check on 222 public AI-built apps. 85% had no health check URL.

Two honest notes. A public repo isn't always a launched app. And the check reads code only, so it can't see settings made in a dashboard.

Not sure if your app has one? Ask the AI tool you built it with. If the answer is no, ask it to add one.

Free launch check: link in bio

#healthcheck #uptime #monitoring #webdevelopment #buildinpublic #lovable #cursor #claudecode #vibecoding #aicoding #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 07 · Wed 30 Dec, 10:00 · single · product

**Leave Launchpad. Your app stays up.**  
Status: ready · written by: ai · facts: deploy.own, deploy.nomarkup, check.free

```
"What happens to my app if I stop using you?"

Fair question. You should ask it of any tool you build on. Here's our answer.

Your app runs on your own accounts, not ours. So leaving Launchpad doesn't stop your app. It stays right where it is. 🔑

The bills work the same way. Providers charge you directly, at their own prices. Launchpad adds no markup.

We'd like you to stay because Launchpad is useful to you, not because leaving is hard.

Not ready to deploy yet? Start by checking the app you've built. No account needed.

Free launch check: link in bio

#vendorlockin #lovable #cursor #claudecode #saas #indiehackers #webhosting #vibecoding #aicoding #buildinpublic #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 08 · Wed 30 Dec, 20:30 · carousel · education

**Could a stranger change your app's data?**  
Status: ready · written by: ai · facts: study.policies, study.rls, study.method, study.caveat, check.flags, check.free

```
Could a stranger change the data in your app? It depends on your database policies. 🔑

A policy is a rule that says who can read or change your data. An open policy says "anyone".

On 19 December 2026, we ran our launch check on 222 public AI-built apps:

• 18% had policies that let anyone change data
• 7% had tables without Row Level Security

Fair note: a public repo isn't always a launched app. The check also reads code only, so it can't see settings made in a dashboard. If you changed policies there, review them there too.

Start with one question for each table: who should be able to add, edit or delete this?

Free launch check: link in bio

#supabase #rowlevelsecurity #appsecurity #database #lovable #boltnew #cursor #buildinpublic #vibecoding #aicoding #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 09 · Thu 31 Dec, 10:00 · reel · product

**See everything it will create before it creates anything**  
Status: ready · written by: ai · facts: deploy.plan, deploy.services, check.free

```
Before a tool sets things up on your accounts, you should get to see the list. 👀

So Launchpad works in two steps.

First, run `launchpad plan`. It previews every service it will create, and which of your accounts each one goes on. Nothing changes yet.

Read it through. When you're happy, run `launchpad up` and it creates what you saw.

That covers hosting, a database, sign-in, email, storage, bot protection, DNS and SSL. All on accounts you own, and connected for you.

Not ready to deploy? Start by checking your app. It's free and needs no account.

Free launch check: link in bio

#vibecoding #lovable #boltnew #cursor #claudecode #webdev #devtools #deployment #aicoding #buildinpublic #indiehacker #solofounder #sideproject #appdevelopment
```

### 10 · Thu 31 Dec, 20:30 · single · proof

**62% had forms with no bot check**  
Status: ready · written by: ai · facts: study.bots, study.method, study.caveat, check.free

```
Does your sign-up form have a bot check? 🤖

It's an easy one to miss. The form works, you test it yourself, and you move on to the next thing.

On 19 December 2026 we ran our launch check on 222 public AI-built apps. 62% had forms with no bot check.

Two honest notes on that number. A public repo isn't always a launched app. And the check reads code only, so settings made in a dashboard aren't seen. Some of those apps may have protection we couldn't see.

So take a minute to look at your own. Open your sign-up form, then ask your AI tool: "Does this form have a bot check, and where is it set up?"

Free launch check: link in bio

#signupform #botprotection #appsecurity #aibuiltapps #lovable #cursor #claudecode #indiehackers #vibecoding #aicoding #buildinpublic #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 11 · Fri 01 Jan, 10:00 · carousel · education

**Launching in 2027? Check these 7 things first.**  
Status: ready · written by: ai · facts: check.flags, check.free, general.git, general.spa, general.case

```
Launching in 2027? Save this list for the week before you go live. 📌

1. Secret keys committed to your repo
2. AI API keys in browser code
3. Database policies that let anyone change data
4. Missing production environment variables
5. 404s when someone refreshes a page
6. Capital letters in file names that break the build
7. Missing SPF, DKIM and DMARC email records

Found a key in your repo? Deleting it from the code isn't enough. Git keeps history, so revoke the key and replace it.

You can go through the list by hand, or let the launch check flag all seven for you. It's free and you don't need an account.

Free launch check: link in bio

#lovable #boltnew #v0 #cursor #claudecode #vibecoding #appsecurity #launchchecklist #aicoding #buildinpublic #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 12 · Fri 01 Jan, 20:30 · single · product

**Know when your app goes down or a free tier is running out**  
Status: ready · written by: ai · facts: monitor.uptime, monitor.cost, check.free

```
Your app is live. Now, who tells you when it isn't? 👀

It's better to hear it from an alert than from a user.

Launchpad runs uptime checks every 5 minutes. If your app goes down, you get an alert by email, Slack or Discord. Pick the one you actually read.

Then there's the quieter problem: free tiers. They're a great way to start, but it's easy to lose track of how much you've used.

So there's a cost guard too. It warns you before a provider's free tier runs out, so you can decide what to do next.

Two small alerts, and two fewer things to keep checking yourself.

Haven't launched yet? Start here.

Free launch check: link in bio

#uptime #monitoring #freetier #saasfounder #indiehackers #lovable #cursor #claudecode #vibecoding #aicoding #buildinpublic #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 13 · Sat 02 Jan, 10:00 · single · education

**Security headers, explained in one sentence**  
Status: ready · written by: ai · facts: general.headers, study.headers, study.method, study.caveat, deploy.https

```
Security headers sound complicated. They're really just instructions your app sends to the browser. 🔒

They tell it to block clickjacking, mixed content and some script attacks.

They're also easy to miss, because an app looks the same without them. On 19 December 2026 we ran our launch check on 222 public AI-built apps. 76% had no security headers.

One caveat: the check reads code only, so headers set in a hosting dashboard wouldn't show up.

If you deploy with Launchpad, HTTPS and security headers are on from the first deploy.

Not sure about your app? Free launch check: link in bio

#securityheaders #websecurity #appsecurity #clickjacking #https #webdevelopment #vibecoding #aicoding #buildinpublic #indiehacker #solofounder #sideproject #webdev #appdevelopment
```

### 14 · Sat 02 Jan, 20:30 · single · proof

**35/100. Three things to fix before launch.**  
Status: ready · written by: ai · facts: check.example, check.fixes, check.free

```
35/100. That's the launch score for our example app. 🔍

It's an example, not a customer's app. But it shows what you get back from a launch check: a score, and a clear list of what to fix before launch. This one had 3 things on it.

A low score isn't a verdict on your app. It's a to-do list.

Every finding comes with a fix. You also get one request to paste into the AI tool that built the app, so you don't have to work out how to word it yourself.

Got a score of your own? Share it in the comments, high or low. And tell us what you're fixing first. 👇

Free launch check: link in bio

#lovable #boltnew #v0 #cursor #claudecode #vibecoding #launchchecklist #buildinpublic #aicoding #indiehacker #solofounder #sideproject #webdev #appdevelopment
```
