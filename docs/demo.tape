# Record a terminal demo GIF with vhs (https://github.com/charmbracelet/vhs):
#   pip install -e . && vhs docs/demo.tape
Output docs/demo.gif
Set FontSize 16
Set Width 1200
Set Height 760
Set Theme "GitHub Dark"
Set TypingSpeed 40ms

Type "post-launch-review --demo | head -24"
Enter
Sleep 4s
Type "post-launch-review examples/prd.md examples/metrics.csv --feedback examples/feedback.csv --out-dir review -q --fail-on kill; echo exit=$?"
Enter
Sleep 3s
Type "ls review"
Enter
Sleep 3s
