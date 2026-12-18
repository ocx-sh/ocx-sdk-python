# doc: retry-delays

# doc-begin
from ocx_sdk.retry import RetryPolicy

policy = RetryPolicy(jitter=False)
for retry in range(1, 5):
    print(f"before retry {retry}: {policy.delay(retry)} seconds")
# doc-end
