from audio_lab.quality.golden import (
    generate_golden_set,
    pcm_codec_loopback,
    verify_golden_set,
    write_verification_report,
)


def test_software_pcm_codec_loopback_is_exact():
    result = pcm_codec_loopback()
    assert result == {"int16": True, "int24": True, "int32": True}


def test_generate_and_verify_golden_pcm(tmp_path):
    generated = generate_golden_set(tmp_path, sample_rates=(48000, 88200), n=32768)
    assert len(generated) == 2
    checks = verify_golden_set(tmp_path)
    assert len(checks) == 2
    assert all(check.passed for check in checks)
    for check in checks:
        assert check.clipped_samples == 0
        assert check.pcm_sha256


def test_full_verification_report(tmp_path):
    report = write_verification_report(
        tmp_path,
        sample_rates=(48000, 96000),
        n=32768,
    )
    assert report["all_passed"] is True
    assert len(report["checks"]) == 2
    assert all(report["codec"].values())
