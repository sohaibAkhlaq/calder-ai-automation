# GitHub Deployment Commands

Copy-paste these commands from the project root.

## Option A: GitHub CLI

```bash
gh auth login
gh repo create calder-ai-automation --public --description "AI-Powered Customer Support Automation System - Complete workflow with classification, auto-response, and analytics dashboard"
git init
git add .
git commit -m "Production release: Enterprise UI with comprehensive testing"
git branch -M main
git remote add origin https://github.com/sohaibAkhlaq/calder-ai-automation.git
git push -u origin main
```

## Option B: Manual Repository Creation

1. Go to:

```text
https://github.com/new
```

2. Create a public repository named:

```text
calder-ai-automation
```

3. Then run:

```bash
git init
git add .
git commit -m "Production release: Enterprise UI with comprehensive testing"
git branch -M main
git remote add origin https://github.com/sohaibAkhlaq/calder-ai-automation.git
git push -u origin main
```

## If Git Remote Already Exists

```bash
git remote set-url origin https://github.com/sohaibAkhlaq/calder-ai-automation.git
git push -u origin main
```

## Screenshot Commit

After taking screenshots:

```bash
git add screenshots/
git commit -m "Add project screenshots"
git push
```
