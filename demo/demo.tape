# Records demo/demo.gif. Run from the repo root after demo/setup.sh, with hunch on PATH.
Output demo/demo.gif

Set Shell "bash"
Set FontSize 17
Set Width 1150
Set Height 700
Set Padding 24
Set Theme "Catppuccin Mocha"
Set TypingSpeed 40ms

Hide
Type "export HUNCHBOOK_HOME=/tmp/hunch-demo/home PS1='$ ' && cd /tmp && clear"
Enter
Show

Type "# every prompt goes through the hook; most get silence"
Enter
Sleep 500ms
Type `echo '{"prompt":"add a dark mode toggle"}' | hunch hook`
Enter
Sleep 1.5s
Type `echo '{"prompt":"billing tests are flaky at midnight","cwd":"/work/shop"}' | hunch hook`
Enter
Sleep 3.5s
Type "hunch show mock-the-clock-in-billing-tests"
Enter
Sleep 4s
