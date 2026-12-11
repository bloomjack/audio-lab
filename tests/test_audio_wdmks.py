from audio_lab.audio_io.wasapi import SoundDeviceBackend
from audio_lab.audio_io.wdmks import WdmKsBackend


def test_wdmks_backend_selects_wdm_ks_hostapi():
    backend = WdmKsBackend()
    assert backend.name == "wdm-ks-portaudio"
    assert backend.hostapi_key == "wdm-ks"
    assert backend._hostapi_matches("Windows WDM-KS")
    assert not backend._hostapi_matches("Windows WASAPI")


def test_wasapi_backend_still_selects_wasapi_only():
    backend = SoundDeviceBackend()
    assert backend._hostapi_matches("Windows WASAPI")
    assert not backend._hostapi_matches("Windows WDM-KS")
