# Local development setup for Windows

> **For:** first-time developers and non-technical project contributors.
>
> **Use this guide to:** install the required programs, start the application, check your work, and
> fix common local problems. For a plain-language explanation of the files you see, use the
> [project file reference](project-files.md).

This guide assumes you are new to software development. You do not need to understand every command
before starting. Follow the steps in order and use the troubleshooting section if something does not
look right.

## What you are setting up

The application has two parts that run together on your computer:

- **Flask** builds the pages and handles requests.
- **Vite** prepares the styling and browser code.

You will install the tools once, run one setup command once, and then start the two parts whenever you
want to work on the application.

## 1. Install the required programs

Install these four programs if they are not already on your computer:

1. [Python 3.12](https://www.python.org/downloads/)
   - During installation, select **Add Python to PATH** if that option appears.
2. [Node.js 22 or newer](https://nodejs.org/)
   - Choose the normal installer and keep its default options.
3. [Visual Studio Code](https://code.visualstudio.com/)
4. [Git](https://git-scm.com/download/win)

Restart Visual Studio Code after installing these programs. A full computer restart is sometimes
needed if Windows cannot find a newly installed program.

## 2. Open the project

1. Open Visual Studio Code.
2. Select **File → Open Folder**.
3. Find the project folder
4. Select **Yes, I trust the authors** if Visual Studio Code asks whether you trust the folder.
5. Select **Install** if Visual Studio Code offers recommended extensions.

The Explorer area on the left should now show files such as `README.md`, `main.py`, and `package.json`.

## 3. Check that Windows can find Python and Node.js

In Visual Studio Code, select **Terminal → New Terminal**. Copy these commands into the terminal one
at a time, pressing Enter after each one:

```powershell
python --version
node --version
npm --version
```

The exact last digits may differ, but the first two results should begin with:

```text
Python 3.12
v22 or a larger number
```

If a command says it is not recognized, return to step 1, install that program, and restart Visual
Studio Code.

## 4. Run the one-time project setup

In the same terminal, copy and run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

The setup can take a few minutes. It creates a private Python environment for this project, installs
the required packages, and creates a local `.env` settings file with a random secret. It does not
change the machine-wide PowerShell execution policy.

The setup is complete when the terminal displays:

```text
Setup complete.
```

You can safely run the setup command again later. It will update dependencies but will not overwrite
an existing `.env` file.

## 5. Start the application

The easiest method uses the included Visual Studio Code task:

1. Select **Terminal → Run Task**.
2. Choose **Development: start app**.
3. Visual Studio Code opens terminals for Flask and Vite.
4. Wait until the Flask terminal mentions `http://127.0.0.1:5001`.
5. Open [http://127.0.0.1:5001](http://127.0.0.1:5001) in a browser.

The page is working when you see the heading **Application overview**.

### Manual start if the task is unavailable

Open two terminals with **Terminal → New Terminal**.

Run this in the first terminal:

```powershell
npm run dev
```

Run this in the second terminal:

```powershell
.\.venv\Scripts\Activate.ps1
flask --debug --app main:app run
```

Keep both terminals open while using the application.

The project automatically uses port 5001 through `.flaskenv`. You do not need to add the port to the
command.

If PowerShell blocks the activation command, run the equivalent command below instead:

```powershell
.\.venv\Scripts\flask.exe --debug --app main:app run
```

## 6. Stop the application

Click inside each running terminal and press **Ctrl+C**. If the terminal asks whether to terminate
the job, type `Y` and press Enter.

## What to do on future days

You do not need to repeat the installation or one-time setup every day.

1. Open the project folder in Visual Studio Code.
2. Select **Terminal → Run Task → Development: start app**.
3. Open <http://127.0.0.1:5001>.
4. Press **Ctrl+C** in both terminals when finished.

Run the setup script again only after dependency files change or when another developer asks you to.

## Check your work before sharing it

Select **Terminal → Run Task → Quality: all checks**. The checks are successful when all three tasks
finish without a red error message. They check formatting, tests, and the production frontend build.

### Format and check Jinja HTML templates

Jinja templates are the `.html` files under `app/templates`. The recommended VS Code extension
formats them when you save. You can also select **Terminal → Run Task → Format: Jinja templates**.

For save formatting to work, open the `GF_PMTT` folder itself in VS Code, not the
parent `dev_env` folder. Install the extensions VS Code recommends, then run **Developer: Reload
Window** once. Open a file such as `app/templates/index.html` and look at the lower-right corner: the
language must say **Jinja HTML**, and the formatter status should show **djLint**. If it says
**HTML**, click it and select **Jinja HTML**. Saving the template will then format it automatically;
`Shift+Alt+F` formats it immediately.

The formatter only changes spacing and layout; it does not change what the page is intended to do.
The **Quality: templates** task performs two checks:

- `djlint --check` confirms that every template is correctly formatted.
- `djlint --lint` finds likely HTML and Jinja mistakes.

To run the same commands manually:

```powershell
.\.venv\Scripts\python.exe -m djlint app/templates --reformat
.\.venv\Scripts\python.exe -m djlint app/templates --check
.\.venv\Scripts\python.exe -m djlint app/templates --lint
```

The Azure pull-request pipeline runs the two checking commands automatically, so incorrectly
formatted or invalid templates cannot be merged into a protected branch.

## Common problems

### `python` is not recognized

Install Python 3.12 again and ensure **Add Python to PATH** is selected. Restart Visual Studio Code.

### `node` or `npm` is not recognized

Install Node.js 22 or newer again, keep the default installer options, and restart Visual Studio
Code.

### The browser says it cannot connect

Confirm both the Flask and Vite terminals are still running. Look for a red error in either terminal.
If one stopped, press **Ctrl+C** in both and start the application again.

### Port 5001 or 5173 is already in use

Another copy of the application may still be running. Find its terminal and press **Ctrl+C**, then
start the application again.

### PowerShell says script execution is disabled

Use the exact setup command from step 4. It bypasses the restriction for that one script only and
does not change the computer's permanent security settings.

### The page has no styling

Vite is not running. Start `npm run dev` in a terminal and refresh the browser.

### You see a missing Vite assets message

For normal development, make sure `.env` contains this line and that Vite is running:

```text
VITE_DEV_SERVER_URL=http://localhost:5173
```

## Files you should keep private

Do not email, upload, or commit the `.env` file. It contains local configuration. The safe
`.env.example` file is the version that should be shared with other developers.

## Read next

- [Project files in plain language](project-files.md) explains what each file and folder is for.
- [Documentation home](README.md) lists every guide by task and audience.
- [Optional Entra ID and Snowflake OAuth plugins](optional-entra-snowflake.md) is needed only when
  your team chooses to add sign-in or Snowflake. The base starter runs without those accounts.
