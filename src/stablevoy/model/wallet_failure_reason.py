from typing import Final


class WalletFailureReason:
    """
    Why a payment from the buyer's wallet failed (the reason of a wallet_failed step). Responses carry it as a plain string, so a reason
    added to the API later reaches you as its name instead of breaking this library; compare with these constants.
    """

    NO_WALLET: Final = "no_wallet"
    """No wallet extension in the browser."""
    NO_ACCOUNT: Final = "no_account"
    """The wallet was locked or shared no account."""
    WRONG_NETWORK: Final = "wrong_network"
    """The wallet stayed on another network."""
    PAIRING_EXPIRED: Final = "pairing_expired"
    """The wallet did not answer in time."""
    SIGNING_UNSUPPORTED: Final = "signing_unsupported"
    """The wallet could not sign this payment."""
    INSUFFICIENT_FUNDS: Final = "insufficient_funds"
    """The wallet had too little funds."""
    NETWORK_REFUSED: Final = "network_refused"
    """The network did not accept the transaction."""
    SERVICE_ERROR: Final = "service_error"
    """Stablevoy refused or did not answer."""
    OTHER: Final = "other"
    """The reason is not known."""
