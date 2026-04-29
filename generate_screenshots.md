# How to Take Screenshots for README

1. Run the app:

```bash
./setup_and_run.sh
```

On Windows:

```cmd
setup_and_run.bat
```

2. Open:

```text
http://localhost:8000
```

3. Save all screenshots into the `screenshots/` folder.

## screenshot-1.png - Main Dashboard

- Full page view showing analytics cards
- Include total tickets, category distribution, and response time
- Use sample data seeded by the setup script

## screenshot-2.png - Classification Demo

- Go to Ticket Input
- Type: `Your app crashed 5 times today. Fix it!`
- Submit the ticket
- Show the animated classification card

## screenshot-3.png - Analytics Charts

- Open the Analytics page
- Show the donut chart, timeline chart, gauge, and keyword cloud

## screenshot-4.png - Dark Mode

- Click the theme icon in the sidebar
- Show the polished dark theme with the dashboard visible

## screenshot-5.png - Bulk Upload

- Open the Ticket Input page
- Show the CSV upload section
- Use `data/sample_tickets.csv` as the selected file

## screenshot-6.png - Response Preview

- Classify a ticket
- Show the response preview area
- Include the copy button and submit response button

## Recommended File Names

```text
screenshots/dashboard.png
screenshots/classifier.png
screenshots/analytics.png
screenshots/bulk.png
screenshots/darkmode.png
screenshots/response-preview.png
```
