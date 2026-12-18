# doc: async-cancel

# doc-begin
from ocx_sdk import CallCancelledError, CancelToken, Ocx

token = CancelToken()
ocx = Ocx.discover().with_cancel(token)

token.cancel()
try:
    ocx.about()
except CallCancelledError as error:
    print(f"cancelled: {error}")
# doc-end
