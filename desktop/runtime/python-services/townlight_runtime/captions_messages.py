# SPDX-License-Identifier: Apache-2.0
"""The only captions messages that the shared staff gateway may pass on to a staff computer."""
from townlight_runtime.webvtt import is_captions_message

NOT_CHECKED = "Check the captions against the recording first."
FILE_CHANGED = "The captions file changed on the way. Choose the file again."
SEND_RECORDING_FIRST = ("Send this recording to the website first. When the status says that the "
                        "website confirmed it, send the captions.")
NOT_A_VIDEO = "The website plays only MP4 video, so it cannot show captions for this file."
RECORDING_CHANGED = "The exact approved public recording is unavailable or changed."
NONE_TO_WITHDRAW = "There are no captions to withdraw for this meeting."
SENTENCES = frozenset({
    NOT_CHECKED, FILE_CHANGED, SEND_RECORDING_FIRST, NOT_A_VIDEO, RECORDING_CHANGED, NONE_TO_WITHDRAW})


def is_known(detail):
    """Say if ``detail`` is exactly one message on the lists; any other text stays on the host."""
    return isinstance(detail, str) and (detail in SENTENCES or is_captions_message(detail))
