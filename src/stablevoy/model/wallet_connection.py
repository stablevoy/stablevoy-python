from typing import Final


class WalletConnection:
    """
    How the buyer's wallet was connected to the payment page (the connection of a wallet_failed or tx_failed step),
    never which wallet it was. Responses carry it as a plain string; compare with these constants.
    """

    EXTENSION: Final = "extension"
    """A browser extension."""
    WALLETCONNECT: Final = "walletconnect"
    TRONLINK: Final = "tronlink"
