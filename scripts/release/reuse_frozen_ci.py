from __future__ import annotations

from reuse_frozen_raster import FROZEN_RASTER_CHANGES


FROZEN_RELEASE_CI_CHANGES: dict[str, tuple[tuple[str, int] | None, tuple[str, int]]] = {
    **FROZEN_RASTER_CHANGES,
    "crates/katana-render-runtime/src/renderer/backends/html_interactive/layout_paint_text.rs": (
        ("74c2985338f77a26ca4693c7c65167eb8a0b9683661313365ca2fe43f393d666", 12487),
        ("836d37a0d230b6c57744990012a0a0051b48ae72f69f4628412794fe425beaa4", 12539),
    ),
    "crates/katana-render-runtime/src/renderer/backends/html_interactive/text_metrics.rs": (
        ("8911449831fede02ac95b9c6d7c05f4f878fcc650b5ed19658ef9360083a9828", 14590),
        ("5657f8734a3c9fdd044ae403d367339b132d76f74c326a712b9f59d6f4ab8356", 14558),
    ),
    "docs/release.md": (
        ("992bc0f65d53ca2cf061f3790942b16ebf6f99e5675fbe0d96d55d621e2959c9", 14759),
        ("7ef501f3b972592c03230d4990dd08f344645708b77a0774ae93bde459698885", 16856),
    ),
    "scripts/build/cargo_capacity_guard_build_script_ownership_test.py": (
        ("58bf94a3be86afd9099a409be4d5adda09d84de22f76848db8ea4b3fa89c413d", 12494),
        ("ac75b54380ec25d9db33e02a9dd5daeb1b968e7e8d41ac9258be1dcf6ee9493c", 12483),
    ),
    "scripts/build/cargo_capacity_guard_native_cli_observation.py": (
        ("ff7b9b550b714ebeb8b1e3d383485172e0898c98023f3a44a9968f0b80a60c1d", 41830),
        ("1ea51ef32fd412cc74e9a759c6b3622b4c71fcb4ffa37620dc980971b93444d9", 41839),
    ),
    "scripts/build/cargo_capacity_guard_selected_cache_ownership_test.py": (
        ("1edcadd87d0f7e579b3588ec0f66729917ca1a4a271ae7ba99346049d3b52a54", 31717),
        ("df7711cc9d361be3c45c4fab95b822e1705a798863f12365cc84278df3964564", 31651),
    ),
    "scripts/build/cargo_capacity_guard_state_integration_test.py": (
        ("bef4beae4fd33c3e90535c7784a3d2d8e8ca708511031e362c8f8a3cd39613d4", 26035),
        ("2323cedcc48b9b33de06a88b1516c5b4f621610553d1b9dbcbc9ab7446abc2cb", 26041),
    ),
    "scripts/build/cargo_capacity_guard_test.py": (
        ("5921ebf8ae93b7ca838bd7a2c66ac6436ba979f94f615ed18983eb1b5f84acef", 320240),
        ("9e4d04ccbe6f268629032ec6b5510218a521a990496a24321a7d56046d624f02", 320247),
    ),
    "scripts/build/cargo_capacity_guard_test_flags.py": (
        None,
        ("73d24a1e07ec142e575e2097b7d1bf57c1c7b261497bca73d80ee3a85feac5ad", 620),
    ),
    "scripts/html/harness-contract_test.ts": (
        ("e15ddfaad6ca26e9ba6c5dbf8ac545b62fe6bfc0c896bb469bbc9e888e5e249b", 267573),
        ("0d84cda60102f0fa91549525c98bd7b30af6582a837222c55a7fe9b48d884911", 267626),
    ),
    "scripts/mermaid/native_cli_build_producer_test.py": (
        ("8ab429d6b676153745f5a3e2b75a43b3f0171e7a68b721caae84ce72c1cb83d6", 40840),
        ("2a38cc9682492b3c32308fb49e9fa425d514fe84eead99376c146d5c2a7c598a", 41380),
    ),
    "scripts/quality/owned-validation-contract.ts": (
        ("5d54691383820cf69afeab163ebcceab672862024aa851d7960bed0e5630e8f2", 220078),
        ("7597b6349c74cf07f1843e353e007770ca6d10d60593530215eeea77ece8714a", 220813),
    ),
    "scripts/quality/owned-validation-contract_test.ts": (
        ("fc9b237e2f8b54442d0d7960c2dc2416bbce30c3822aa5f5fb13d73ad016590e", 258364),
        ("d40a768dad00000e376b015b06147fc978dfd106cb97cf967ed84fd2014fe939", 259576),
    ),
    "scripts/release/release_workflow_contract_test.py": (
        ("e5c9c9380b0529688bd3c155afe28bd414b70901ed16bb0473d801da7fdae1ce", 57715),
        ("5ffe5c31c4332a71ada27b24a124f09162ba52e50b9a774816e92d16a9395ef4", 59058),
    ),
    "scripts/release/verify_dependency_freshness.py": (
        ("0b16e432a30e4cba011e4b6ce51d87868909a76b3160c13e19ab172d0c07398f", 60302),
        ("11429926e6c5d9892eb862da1ebc5660d66a424b5b63c198030441acbdac9e67", 62663),
    ),
    "scripts/release/verify_dependency_freshness_test.py": (
        ("1f722913d873e65b6116a0bac56731c0efdedcdcea17cd582d40f05ecdf252e5", 76536),
        ("7e75f813a434ca53ca52021072ffc46a01a15538cbb825ce092bd11438d0710b", 79632),
    ),
    "scripts/runtime-bundles/native-width-consumer-contract.ts": (
        ("80fc2a636b71b33e62f60378ded967fdd412f763968a5a4fb9ba8d30139d2988", 1369),
        ("21cab7b2cfe3eaf041153dfc479a732920df1e53091230198b4eb1382abdb688", 1369),
    ),
}


def frozen_release_ci_change(path: str, old: tuple[str, int] | None,
                             new: tuple[str, int] | None, old_mode: str | None,
                             new_mode: str | None) -> bool:
    release_ci = FROZEN_RELEASE_CI_CHANGES.get(path)
    return (release_ci is not None and (old, new) == release_ci
            and old_mode == (None if old is None else "100644") and new_mode == "100644")
