# SkolaOffline-CLI
SkolaOffline is our project which is an unnoficial client for Skola Online. This is the command line interface for the project written in python. The program uses the default endpoint https://aplikace.skolaonline.cz/ so we are sorry for the students from Plzeň.  We decided to write the cli in order to figure out what is necessary for the full version [coming soon™](https://github.com/SkolaOffline/skolaoffline). 

## Installation
You need Python 3.9 or newer. Download or clone the repository, open a terminal in its folder and install the dependencies (a virtual environment keeps your system clean):

```
python -m venv .venv
.venv/bin/pip install -r requirements.txt      # Windows: .venv\Scripts\pip
```

## Login
Access to [Skola Online](https://www.skolaonline.cz/) is provided by your school. Both **student and parent accounts** work. Create a file called `credentials` (no extension) next to `main.py`:

```
Your_Username
Your_Password
```

Alternatively set the environment variables `SKOLAONLINE_USERNAME` and `SKOLAONLINE_PASSWORD`.

The access and refresh tokens are stored in a file called `token` (readable only by you) and renewed automatically: first with the refresh token, then with your credentials. Logging in on another device invalidates the refresh token, which is why keeping the credentials around is recommended. Both files are in `.gitignore` - never commit them.

Schools running on their own instance (e.g. Plzeň) can point the client elsewhere with `SKOLAONLINE_URL`, e.g. `SKOLAONLINE_URL=https://skola.plzen-edu.cz/solapi/api`.

## Usage
Run `python main.py` with one or more of the options below. Options can be combined (`python main.py -t -m -z`).

| Command   | Arguments | Description |
|-----------|-----------|-------------|
| Help      | `-h`, `--help` | Shows all available options. |
| Timetable | `-t`, `--timetable` | Timetable for the current week (the following week on weekends), including school events and substitutions. Columns follow the lessons your school actually has. |
|           | `-w N`, `--week N` | Shifts the timetable by N weeks (`1` = next week, `-1` = last week). |
| Marks     | `-m`, `--marks` | Marks for each subject with averages; the class average is shown when the school publishes it. |
| Absences  | `-a`, `--absences` | Absences in the current semester: by day, by subject and in total. |
| Homework  | `-u`, `--homework` | Homework from the homework module. Many schools send homework as messages instead, so an empty list does not mean there is none. |
| Report    | `-r`, `--report` | Semester reports (certificates) with final marks. |
| Messages  | `-z`, `--messages` | Received messages with index numbers; unread ones and attachments are marked. |
|           | `--days N` | Messages from the last N days (default 31). |
|           | `--unread` | Only unread messages. |
| Message   | `-k N`, `--message N` | Full text of message number N from the list above (use the same `--days`/`--unread`). Reading a message here does not mark it as read. |
| Children  | `--children` | Parent accounts: lists the children on the account. |
|           | `-c CHILD`, `--child CHILD` | Parent accounts: only this child, given by its number or a part of its name (`-c 2`, `-c petr`). Without it everything is printed for every child. |

The exit code is `0` on success and `1` when anything failed; a failing section (for example a module your school has switched off) does not stop the others.

## API
The client talks to the same REST API as the official mobile app. The vendor publishes its OpenAPI specification at <https://aplikace.skolaonline.cz/solapi/swagger/v1/swagger.json>; `api.py` is a thin wrapper around it. The API is not officially supported for third-party apps and may change.

## Tests
The parsers and printers have offline tests that need no account:

```
python -m unittest discover tests
```

## Contributing
If you want to contribute to the project, you can fork the repository and make a pull request. We will review the pull request and merge it if it is good.

## License
DSMS license - don't snatch my stuff license

MIT License

Permission is hereby granted, free of charge, to any person obtaining
a copy of this software and associated documentation files (the
"Software"), to deal in the Software without restriction, including
without limitation the rights to use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, and to
permit persons to whom the Software is furnished to do so, subject to
the following conditions:

The above copyright notice and this permission notice shall be
included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
