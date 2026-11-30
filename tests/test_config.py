from pathlib import Path

import pytest
import yaml

from audio_transcriber.config import (
    BUILT_IN_CONFIG,
    SCHEMA_VERSION,
    AzureSpeechTranscriptionConfig,
    ConfigError,
    LocalTranscriptionConfig,
    config_example_text,
    initialize_user_config,
    migrate_config_file,
    resolve_config,
)


def test_config_precedence_deep_merge_sources_and_schema_reports(tmp_path: Path) -> None:
    home = tmp_path / "home"
    cwd = tmp_path / "work"
    explicit = tmp_path / "explicit.yaml"
    (home / ".tkn" / "audio_transcriber").mkdir(parents=True)
    (cwd / ".tkn").mkdir(parents=True)
    (home / ".tkn" / "audio_transcriber" / "config.yaml").write_text(
        'schema_version: "5.0.0"\n'
        "transcription_profiles:\n"
        "  local:\n"
        "    local-small:\n"
        "      language: en\n"
        "      chunk_seconds: 100\n",
        encoding="utf-8",
    )
    (cwd / ".tkn" / "config.yaml").write_text(
        'schema_version: "5.0.0"\n'
        "transcription_profiles:\n"
        "  local:\n"
        "    local-small:\n"
        "      chunk_seconds: 200\n"
        "      beam_size: 2\n",
        encoding="utf-8",
    )
    explicit.write_text(
        'schema_version: "5.0.7"\n'
        "transcription_profiles:\n"
        "  local:\n"
        "    local-small:\n"
        "      beam_size: 3\n"
        "      model: medium\n",
        encoding="utf-8",
    )

    resolved = resolve_config(
        cwd=cwd,
        home=home,
        explicit_config=explicit,
        cli_overrides={"model": "small", "device": "cuda"},
    )

    assert resolved.values["language"] == "en"
    assert resolved.values["chunk_seconds"] == 200
    assert resolved.values["beam_size"] == 3
    assert resolved.values["model"] == "small"
    assert resolved.values["device"] == "cuda"
    assert resolved.sources["language"].startswith("user config:")
    assert resolved.sources["chunk_seconds"].startswith("working-directory config:")
    assert resolved.sources["beam_size"].startswith("explicit config:")
    assert resolved.sources["model"] == "CLI option"
    assert resolved.sources["compute_type"] == "built-in default"
    assert "schema_version" not in resolved.sources
    assert [source["kind"] for source in resolved.config_sources] == [
        "built_in",
        "user",
        "working_directory",
        "explicit",
    ]
    assert resolved.config_sources[-1]["schema_version"] == "5.0.7"
    assert resolved.sources["provider"] == "built-in default"
    assert all(
        source["effective_schema_version"] == SCHEMA_VERSION
        for source in resolved.config_sources
    )
    assert not resolved.has_in_memory_migrations


def test_named_profiles_can_select_multiple_local_models(tmp_path: Path) -> None:
    default = resolve_config(cwd=tmp_path, home=tmp_path / "home")
    large = resolve_config(
        cwd=tmp_path, home=tmp_path / "home", profile="local/local-large"
    )

    assert default.active_mode == "local"
    assert default.active_profile == "local-small"
    assert isinstance(default.transcription, LocalTranscriptionConfig)
    assert default.values["model"] == "small"
    assert large.active_profile == "local-large"
    assert large.active_profile_source == "CLI option"
    assert large.values["provider"] == "faster-whisper"
    assert large.values["model"] == "large-v3"


def test_custom_profile_inherits_provider_defaults(tmp_path: Path) -> None:
    config = tmp_path / "config.yaml"
    config.write_text(
        'schema_version: "5.0.0"\n'
        "transcription:\n"
        "  profile: local/local-gpu\n"
        "transcription_profiles:\n"
        "  local:\n"
        "    local-gpu:\n"
        "      provider: faster-whisper\n"
        "      model: medium\n"
        "      device: cuda\n",
        encoding="utf-8",
    )

    resolved = resolve_config(
        cwd=tmp_path, home=tmp_path / "home", explicit_config=config
    )

    assert resolved.active_mode == "local"
    assert resolved.active_profile == "local-gpu"
    assert resolved.profile_selector == "local/local-gpu"
    assert resolved.active_mode_source == resolved.active_profile_source
    assert resolved.active_profile_source.startswith("explicit config:")
    assert resolved.sources["provider"].startswith("explicit config:")
    assert resolved.values["model"] == "medium"
    assert resolved.values["device"] == "cuda"
    assert resolved.values["language"] == "ja"


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("folders:\n  output: .\n", "schema_version is required"),
        ("schema_version: 99\n", "expected a quoted MAJOR.MINOR.PATCH"),
        ('schema_version: "2"\n', "expected a quoted MAJOR.MINOR.PATCH"),
        ('schema_version: "2.0"\n', "expected a quoted MAJOR.MINOR.PATCH"),
        ('schema_version: "2.0.0-rc1"\n', "expected a quoted MAJOR.MINOR.PATCH"),
        ('schema_version: "0.9.0"\n', "Unsupported older schema_version"),
        ("schema_version: 1\n", "expected a quoted MAJOR.MINOR.PATCH"),
        ('schema_version: "1.1.0"\n', "Unsupported older schema_version"),
        ('schema_version: "2.0.0"\n', "Unsupported older schema_version"),
        ('schema_version: "3.3.0"\n', "Unsupported older schema_version"),
        ('schema_version: "4.0.0"\n', "no migration path is available"),
        ('schema_version: "5.1.0"\n', "Unsupported newer schema_version"),
        ('schema_version: "6.0.0"\n', "Unsupported newer schema_version"),
        ('schema_version: "5.0.0"\nunknown_key: value\n', "Unknown config key"),
        (
            'schema_version: "5.0.0"\n'
            "transcription_profiles:\n"
            "  local:\n"
            "    local-small:\n"
            "      chunk_seconds: false\n",
            "must be an integer",
        ),
        (
            'schema_version: "5.0.0"\nprocessing:\n  heartbeat_seconds: 0\n',
            "greater than zero",
        ),
        (
            'schema_version: "5.0.0"\ntranscription:\n  profile: local/missing\n',
            "Unknown transcription profile",
        ),
        (
            'schema_version: "5.0.0"\ntranscription:\n  profile: local-small\n',
            "transcription.profile must be local/NAME or cloud/NAME",
        ),
        (
            'schema_version: "5.0.0"\ntranscription:\n  profile: edge/local-small\n',
            "transcription.profile must be local/NAME or cloud/NAME",
        ),
        (
            'schema_version: "5.0.0"\ntranscription:\n  profile: local/\n',
            "transcription.profile must be local/NAME or cloud/NAME",
        ),
        (
            'schema_version: "5.0.0"\n'
            "transcription:\n"
            "  active:\n"
            "    mode: local\n"
            "    profile: local-small\n",
            "Unknown config key.* at transcription: active",
        ),
        (
            'schema_version: "5.0.0"\ntranscription_profiles:\n  edge: {}\n',
            "Unknown config key.* at transcription_profiles: edge",
        ),
        (
            'schema_version: "5.0.0"\n'
            "transcription_profiles:\n"
            "  local:\n"
            "    local-small:\n"
            "      provider: azure-speech-fast\n",
            "provider must be 'faster-whisper' for a local profile",
        ),
        (
            'schema_version: "5.0.0"\n'
            "transcription_profiles:\n"
            "  cloud:\n"
            "    azure-ja:\n"
            "      provider: faster-whisper\n",
            "provider must be 'azure-speech-fast' for a cloud profile",
        ),
        (
            'schema_version: "5.0.0"\n'
            "transcription_profiles:\n"
            "  local:\n"
            "    custom:\n"
            "      model: medium\n",
            r"transcription_profiles\.local\.custom\.provider is required",
        ),
        (
            'schema_version: "5.0.0"\ngeneration:\n  active_profile: codex\n',
            "Unknown config key.* at generation: active_profile",
        ),
        (
            'schema_version: "5.0.0"\n'
            "transcription_profiles:\n"
            "  local:\n"
            "    invalid:\n"
            "      provider: faster-whisper\n"
            "      endpoint: https://example.invalid\n",
            "Unknown config key.* at transcription_profiles.local.invalid: endpoint",
        ),
    ],
)
def test_invalid_config_is_rejected(tmp_path: Path, content: str, message: str) -> None:
    config = tmp_path / "config.yaml"
    config.write_text(content, encoding="utf-8")
    with pytest.raises(ConfigError, match=message):
        resolve_config(cwd=tmp_path, home=tmp_path / "home", explicit_config=config)


def test_each_config_source_is_validated_before_merge(tmp_path: Path) -> None:
    home_config = tmp_path / "home" / ".tkn" / "audio_transcriber" / "config.yaml"
    home_config.parent.mkdir(parents=True)
    home_config.write_text(
        'schema_version: "5.0.0"\nprocessing:\n  heartbeat_seconds: false\n',
        encoding="utf-8",
    )
    explicit = tmp_path / "explicit.yaml"
    explicit.write_text(
        'schema_version: "5.0.0"\nprocessing:\n  heartbeat_seconds: 60\n',
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="must be an integer"):
        resolve_config(
            cwd=tmp_path,
            home=tmp_path / "home",
            explicit_config=explicit,
        )


def test_provider_cannot_be_overridden_independently(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="cannot be overridden independently"):
        resolve_config(
            cwd=tmp_path,
            home=tmp_path / "home",
            cli_overrides={"provider": "azure-speech-fast"},
        )


def test_provider_specific_cli_options_must_match_selected_mode(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="cloud-only option"):
        resolve_config(
            cwd=tmp_path,
            home=tmp_path / "home",
            cli_overrides={
                "azure_speech_endpoint": "https://example.cognitiveservices.azure.com/"
            },
        )
    with pytest.raises(ConfigError, match="local-only option"):
        resolve_config(
            cwd=tmp_path,
            home=tmp_path / "home",
            profile="cloud/azure-ja",
            cli_overrides={
                "azure_speech_endpoint": "https://example.cognitiveservices.azure.com/",
                "model": "medium",
            },
        )


def test_schema_version_cannot_be_a_cli_override(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="cannot be a CLI override"):
        resolve_config(
            cwd=tmp_path,
            home=tmp_path / "home",
            cli_overrides={"schema_version": "5.0.0"},
        )


def test_relative_paths_are_resolved_from_current_working_directory(
    tmp_path: Path,
) -> None:
    config = tmp_path / "config.yaml"
    config.write_text(
        'schema_version: "5.0.0"\nfolders:\n  output: relative/output\n',
        encoding="utf-8",
    )
    resolved = resolve_config(cwd=tmp_path, home=tmp_path / "home", explicit_config=config)
    assert resolved.path("output_dir") == (tmp_path / "relative" / "output").resolve()


def test_folders_output_accepts_only_year_placeholder(tmp_path: Path) -> None:
    accepted = _write(
        tmp_path / "ok.yaml", 'schema_version: "5.0.0"\nfolders:\n  output: out/{year}\n'
    )
    resolved = resolve_config(cwd=tmp_path, home=tmp_path / "home", explicit_config=accepted)
    assert resolved.path("output_dir") == (tmp_path / "out" / "{year}").resolve()

    rejected = _write(
        tmp_path / "bad.yaml", 'schema_version: "5.0.0"\nfolders:\n  output: out/{month}\n'
    )
    with pytest.raises(ConfigError, match="folders.output uses unsupported placeholder"):
        resolve_config(cwd=tmp_path, home=tmp_path / "home", explicit_config=rejected)


def test_output_dir_defaults_to_current_working_directory(tmp_path: Path) -> None:
    resolved = resolve_config(cwd=tmp_path, home=tmp_path / "home")

    assert resolved.path("output_dir") == tmp_path.resolve()
    assert resolved.sources["output_dir"] == "built-in default"


def test_packaged_example_has_hierarchical_complete_schema(tmp_path: Path) -> None:
    text = config_example_text()
    loaded = yaml.safe_load(text)

    assert text.splitlines()[0] == f'schema_version: "{SCHEMA_VERSION}"'
    assert loaded["schema_version"] == SCHEMA_VERSION
    assert set(loaded) == {
        "schema_version", "sources", "processing", "transcription", "folders",
        "generation", "transcription_profiles", "genai_profiles",
    }
    built_in = {
        key: value for key, value in loaded.items()
        if key not in {"schema_version", "sources"}
    }
    assert built_in == BUILT_IN_CONFIG
    assert loaded["genai_profiles"] == {
        "codex-default": {"provider": "codex", "model": None},
        "claude-default": {"provider": "claude-code", "model": None},
        "copilot-default": {"provider": "github-copilot", "model": None},
        "antigravity-default": {"provider": "antigravity", "model": None},
    }
    assert loaded["generation"] == {"genai_profile": "codex-default", "max_candidates": 30}
    assert loaded["sources"] == {}
    assert loaded["transcription"] == {"profile": "local/local-small"}
    assert set(loaded["transcription_profiles"]["local"]) == {
        "local-small",
        "local-large",
        "gpu-quality",
        "gpu-fast",
    }
    assert set(loaded["transcription_profiles"]["cloud"]) == {"azure-ja"}
    assert {
        profile["provider"] for profile in loaded["transcription_profiles"]["local"].values()
    } == {"faster-whisper"}
    assert resolve_config(cwd=tmp_path, home=tmp_path / "home").values["model"] == "small"


def test_config_init_is_idempotent_and_protects_edited_config(tmp_path: Path) -> None:
    target = tmp_path / "config.yaml"

    planned = initialize_user_config(target, dry_run=True)
    assert planned["status"] == "planned"
    assert not target.exists()

    created = initialize_user_config(target)
    unchanged = initialize_user_config(target)
    target.write_text("schema_version: 1\nmodel: edited\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="different content"):
        initialize_user_config(target)
    replaced = initialize_user_config(target, force=True)

    assert created["status"] == "created"
    assert unchanged["status"] == "unchanged"
    assert replaced["status"] == "replaced"
    assert target.read_text(encoding="utf-8") == config_example_text()
    backup = Path(str(replaced["backup_path"]))
    assert backup.read_text(encoding="utf-8") == "schema_version: 1\nmodel: edited\n"


def test_config_migrate_leaves_current_schema_unchanged(tmp_path: Path) -> None:
    target = tmp_path / "config.yaml"
    text = 'schema_version: "5.0.3"\nfolders:\n  output: .\n'
    target.write_text(text, encoding="utf-8")

    result = migrate_config_file(target, dry_run=True)
    assert migrate_config_file(target) == result

    assert result["status"] == "unchanged"
    assert result["schema_version"] == "5.0.3"
    assert result["effective_schema_version"] == SCHEMA_VERSION
    assert target.read_text(encoding="utf-8") == text
    assert not list(tmp_path.glob("*.bak*"))


def test_azure_profile_requires_valid_endpoint_only_when_selected(tmp_path: Path) -> None:
    local = resolve_config(cwd=tmp_path, home=tmp_path / "home")
    assert local.values["provider"] == "faster-whisper"

    with pytest.raises(ConfigError, match="azure_speech_endpoint is required"):
        resolve_config(cwd=tmp_path, home=tmp_path / "home", profile="cloud/azure-ja")

    azure = tmp_path / "azure.yaml"
    azure.write_text(
        'schema_version: "5.0.0"\n'
        "transcription_profiles:\n"
        "  cloud:\n"
        "    azure-ja:\n"
        "      endpoint: https://example.cognitiveservices.azure.com/\n",
        encoding="utf-8",
    )
    resolved = resolve_config(
        cwd=tmp_path,
        home=tmp_path / "home",
        explicit_config=azure,
        profile="cloud/azure-ja",
    )
    assert isinstance(resolved.transcription, AzureSpeechTranscriptionConfig)
    assert resolved.values["provider"] == "azure-speech-fast"
    assert resolved.sources["provider"] == "built-in default"
    assert resolved.values["azure_speech_api_version"] == "2025-10-15"


def test_cloud_upload_approval_cannot_be_saved_in_config(tmp_path: Path) -> None:
    config = tmp_path / "config.yaml"
    config.write_text(
        'schema_version: "5.0.0"\n'
        "transcription:\n"
        "  allow_cloud_upload: true\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="Unknown config key"):
        resolve_config(cwd=tmp_path, home=tmp_path / "home", explicit_config=config)


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_sources_resolve_defaults_and_paths_relative_to_their_config(tmp_path: Path) -> None:
    config = _write(
        tmp_path / "configs" / "config.yaml",
        'schema_version: "5.0.0"\n'
        "sources:\n"
        "  recordings:\n"
        "    input_dir: inbox\n"
        "    output_dir: 'out/{year}'\n"
        "    archive:\n"
        "      dir: 'archive/{year}'\n"
        "  plain:\n"
        "    input_dir: plain-inbox\n"
        "    output_dir: plain-out\n"
        "    include: ['*.wav']\n"
        "    min_age_seconds: 0\n"
        "    profile: local/local-small\n",
    )
    resolved = resolve_config(cwd=tmp_path, home=tmp_path / "home", explicit_config=config)
    recordings, plain = resolved.input_sources
    base = (tmp_path / "configs").resolve()

    assert recordings.name == "recordings"
    assert recordings.input_dir == base / "inbox"
    assert recordings.output_dir == str(base / "out" / "{year}")
    assert recordings.include[0] == "*.flac"
    assert recordings.min_age_seconds == 30
    assert recordings.profile is None
    assert recordings.archive is not None
    assert recordings.archive.directory == str(base / "archive" / "{year}")
    assert recordings.archive.name == "created-time"
    assert recordings.archive.delete_source is False
    assert plain.include == ("*.wav",)
    assert plain.min_age_seconds == 0
    assert plain.profile == "local/local-small"
    assert plain.archive is None
    assert resolved.display()["sources"][0]["archive"]["name"] == "created-time"


def test_later_config_replaces_or_removes_a_source_entry(tmp_path: Path) -> None:
    home = tmp_path / "home"
    _write(
        home / ".tkn" / "audio_transcriber" / "config.yaml",
        'schema_version: "5.0.0"\n'
        "sources:\n"
        "  keep:\n"
        "    input_dir: a\n"
        "    output_dir: b\n"
        "    min_age_seconds: 5\n"
        "  drop:\n"
        "    input_dir: c\n"
        "    output_dir: d\n",
    )
    explicit = _write(
        tmp_path / "explicit.yaml",
        'schema_version: "5.0.0"\n'
        "sources:\n"
        "  keep:\n"
        "    input_dir: e\n"
        "    output_dir: f\n"
        "  drop:\n",
    )
    resolved = resolve_config(cwd=tmp_path, home=home, explicit_config=explicit)

    assert [source.name for source in resolved.input_sources] == ["keep"]
    keep = resolved.input_sources[0]
    # The entry is replaced as a whole: the inherited min_age_seconds does not leak.
    assert keep.min_age_seconds == 30
    assert keep.input_dir == tmp_path.resolve() / "e"


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("  bad name:\n    input_dir: a\n    output_dir: b\n", "Source names"),
        ("  s:\n    output_dir: b\n", "input_dir is required"),
        ("  s:\n    input_dir: a\n", "output_dir is required"),
        ("  s:\n    input_dir: a\n    output_dir: 'b/{month}'\n", "unsupported placeholder"),
        ("  s:\n    input_dir: 'a/{year}'\n    output_dir: b\n", "unsupported placeholder"),
        ("  s:\n    input_dir: a\n    output_dir: 'b/{year'\n", "unbalanced brace"),
        ("  s:\n    input_dir: a\n    output_dir: b\n    include: []\n", "include"),
        ("  s:\n    input_dir: a\n    output_dir: b\n    min_age_seconds: -1\n", "zero or greater"),
        ("  s:\n    input_dir: a\n    output_dir: b\n    extra: 1\n", "Unknown config key"),
        ("  s:\n    input_dir: a\n    output_dir: b\n    archive:\n      name: original\n",
         "archive.dir is required"),
        ("  s:\n    input_dir: a\n    output_dir: b\n    archive:\n      dir: c\n"
         "      name: moved\n", "archive.name"),
        ("  s:\n    input_dir: a\n    output_dir: b\n    archive:\n      dir: c\n"
         "      delete_source: 'yes'\n", "delete_source"),
    ],
)
def test_invalid_sources_are_rejected(tmp_path: Path, body: str, message: str) -> None:
    config = _write(tmp_path / "config.yaml", f'schema_version: "5.0.0"\nsources:\n{body}')
    with pytest.raises(ConfigError, match=message):
        resolve_config(cwd=tmp_path, home=tmp_path / "home", explicit_config=config)


def test_source_keeps_its_own_profile_and_archive_name(tmp_path: Path) -> None:
    config = _write(
        tmp_path / "config.yaml",
        'schema_version: "5.0.0"\n'
        "transcription:\n  profile: cloud/azure-ja\n"
        "sources:\n  s:\n    input_dir: a\n    output_dir: b\n"
        "    profile: local/gpu-quality\n"
        "    archive:\n      dir: c\n      name: created-time-original\n",
    )
    # The file's own selection needs an endpoint. `pull` resolves each source with the
    # source's profile instead (tests/test_pull.py), as the explicit selector does here.
    with pytest.raises(ConfigError, match="azure_speech_endpoint is required"):
        resolve_config(cwd=tmp_path, home=tmp_path / "home", explicit_config=config)
    resolved = resolve_config(
        cwd=tmp_path, home=tmp_path / "home", explicit_config=config, profile="local/gpu-quality"
    )
    source = resolved.input_sources[0]
    assert source.profile == resolved.profile_selector == "local/gpu-quality"
    assert resolved.active_profile_source == "CLI option"
    assert source.archive is not None
    assert source.archive.name == "created-time-original"

