# VIT LMS Assignment Agent

An AI-powered agent that automates checking assignments, tracking deadlines, and notifying you about pending work on VIT LMS (lms.vit.ac.in).

## Features

- 🔐 **Automated Login**: Securely logs into VIT LMS with your credentials
- 📋 **Assignment Discovery**: Automatically finds all assignments across your courses
- ⏰ **Deadline Tracking**: Identifies and alerts you about upcoming deadlines
- 🚨 **Urgent Alerts**: Highlights assignments due within 7 days
- 💾 **Data Export**: Saves assignment information to JSON file

## Prerequisites

1. **Python 3.7+** installed on your system
2. **Google Chrome** browser installed
3. **ChromeDriver** - The agent will attempt to use webdriver-manager, but you may need to install it manually

## Installation

1. Clone or download this repository

2. Install required packages:
```bash
pip install -r requirements.txt
```

3. Set up your credentials:
   - Copy `config.json.example` to `config.json`
   - Edit `config.json` and add your VIT LMS username and password:
   ```json
   {
     "username": "your_username",
     "password": "your_password",
     "headless": true,
     "excluded_courses": [
       "Course Name 1",
       "Course Name 2"
     ]
   }
   ```
   
   **Optional:** Add course names to `excluded_courses` array to skip checking those courses. You can use partial names - the agent will match any course containing that text.

## Usage

Run the agent:
```bash
python lms_agent.py
```

The agent will:
1. Log into VIT LMS
2. Navigate through your courses
3. Find all assignments
4. Analyze each assignment with AI (if enabled)
5. Display them with deadlines and AI insights
6. Alert you about urgent deadlines
7. Provide overall AI analysis and prioritization
8. Save the information to `assignments.json`

### Options

- **Headless Mode**: The agent runs in headless mode by default (no browser window). Set `"headless": false` in `config.json` to see the browser
- **Manual Credentials**: If `config.json` doesn't exist, the agent will prompt you for credentials
- **Course Filtering**: Add `"excluded_courses"` array in `config.json` to skip specific courses (see below)

## Output

The agent provides:
- Console output with all found assignments
- Deadline alerts for urgent assignments
- A JSON file (`assignments.json`) with all assignment details

### Example Output:
```
============================================================
Found 5 Assignment(s)
============================================================

1. Assignment 1: Data Structures
   Course: CS2001
   Due Date: 15/12/2024
   ⚠️  Due in 3 day(s) - URGENT!
   Status: Not Submitted
   URL: https://lms.vit.ac.in/mod/assign/view.php?id=12345
```

## Important Notes

⚠️ **Security**: 
- Never commit `config.json` with your actual credentials to version control
- Keep your credentials secure

⚠️ **LMS Structure**: 
- VIT LMS structure may vary, and the agent may need adjustments
- If assignments aren't found automatically, you may need to manually navigate after login

⚠️ **Automation Limitations**:
- The agent can **check** and **track** assignments
- The agent can **open assignments in browser** for you to work on
- For actually **completing** assignments, you'll need to do that manually (the agent helps you find and access them)
- The agent helps you stay organized and aware of deadlines

## How It Works

1. **Login**: The agent logs into VIT LMS using your credentials
2. **Discovery**: It navigates through your courses to find all assignments
3. **Tracking**: It extracts assignment details including names, courses, and deadlines
4. **Alerts**: It identifies urgent deadlines (within 7 days) and notifies you
5. **Access**: Optionally opens urgent assignments in browser tabs for easy access
6. **Export**: Saves all assignment data to a JSON file for reference

## Course Filtering

You can exclude specific courses from being checked by adding them to the `excluded_courses` array in `config.json`:

```json
{
  "username": "your_username",
  "password": "your_password",
  "headless": true,
  "excluded_courses": [
    "Mathematics",
    "Physics Lab",
    "Old Course Name"
  ]
}
```

The agent will skip any course whose name contains any of the excluded course names (case-insensitive matching). This is useful if you want to:
- Skip completed or archived courses
- Focus only on current semester courses
- Exclude courses you're not actively taking

## AI Integration

The agent includes AI-powered analysis capabilities to help you understand and prioritize your assignments.

### Supported AI Providers

1. **OpenAI** (GPT-3.5, GPT-4)
   ```json
   "ai": {
     "provider": "openai",
     "api_key": "sk-...",
     "model": "gpt-3.5-turbo"
   }
   ```

2. **Anthropic** (Claude)
   ```json
   "ai": {
     "provider": "anthropic",
     "api_key": "sk-ant-...",
     "model": "claude-3-haiku-20240307"
   }
   ```

3. **Ollama** (Local models - free!)
   ```json
   "ai": {
     "provider": "ollama",
     "api_key": "not-needed",
     "model": "llama2",
     "base_url": "http://localhost:11434"
   }
   ```

### What AI Does

- **Individual Assignment Analysis**: Summarizes what each assignment requires, estimates time needed, and suggests priority
- **Overall Strategy**: Provides prioritization order, total workload estimate, and study strategy
- **Risk Assessment**: Identifies assignments at risk of being late
- **Time Management**: Suggests daily schedules based on deadlines

### Setting Up Ollama (Free Local AI)

1. Install Ollama: https://ollama.ai
2. Pull a model: `ollama pull llama2`
3. Configure in `config.json` with `"provider": "ollama"`

## Troubleshooting

### ChromeDriver Issues
If you encounter ChromeDriver errors:
1. Make sure Chrome is up to date
2. Install ChromeDriver manually or use webdriver-manager:
   ```bash
   pip install webdriver-manager
   ```

### Login Issues
- Verify your credentials are correct
- Check if VIT LMS requires CAPTCHA (may need manual intervention)
- Ensure you have internet connectivity

### No Assignments Found
- The LMS structure might have changed
- Try running with `"headless": false` in `config.json` to see what's happening
- You may need to adjust the selectors in the code

## Customization

You can modify `lms_agent.py` to:
- Adjust deadline alert thresholds
- Change how assignments are extracted
- Add email notifications
- Integrate with calendar apps
- Add assignment submission automation (advanced)

## Disclaimer

This tool is for educational purposes. Use responsibly and in accordance with VIT's terms of service. The agent helps you track assignments but completing them is your responsibility.

## License

This project is provided as-is for personal use.

