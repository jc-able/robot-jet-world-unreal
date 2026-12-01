import sys, re
for line in sys.stdin:
    sys.stdout.write(re.sub(r'https?://\S+?(?=["\s]|$)', '<url>', line)); sys.stdout.flush()
