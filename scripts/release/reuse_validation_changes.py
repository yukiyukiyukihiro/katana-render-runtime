from __future__ import annotations




# WHY: 固定epoch後の検証専用cohortを実Git blob単位で限定する。
VALIDATION_COHORT_ADDITIONS: dict[str, tuple[str, int]] = {
    "scripts/drawio/candidate-svg-rasterize.ts": ("22b874614043742c806cbdb77862f37212480e4201eb0aad4a940cfba74bedda", 3621),
    "scripts/drawio/full_compare_inventory_test.ts": ("042093a5ccdea86f96d1eb3a6d732f0d6651cf63bb8f5466960c169eb9375215", 5165),
    "scripts/drawio/svg-capture.ts": ("b2fc26287b3d4a336db4497cb3f54039f9168295f3aff40f02dad5bc63868a79", 4476),
    "scripts/drawio/svg_capture_browser_test.ts": ("613745c16e650b4031477ba20aaf71cdf62b3b40385f504b12eb99a95f2b14d1", 1809),
    "scripts/drawio/svg_capture_test.ts": ("b706b5f2f43b71a6b14c4958646eea6e3c38afad8b0bc9f71cfbe2b391e479fe", 1532),
    "scripts/release/html_performance_same_binary_diagnostic.py": ("0f6a3ce678431eeb59bc021b390c5e71b0fb3005a5e33538fccc92b3706c6a12", 10533),
    "scripts/release/html_performance_same_binary_diagnostic_test.py": ("5cbeccc03f1b5093ad5c0ac992e17203071d9bd831b98decea602b95188bef01", 1722),
}
VALIDATION_COHORT_CHANGES: dict[str, tuple[tuple[str, int], tuple[str, int]]] = {
    "Justfile": (("5c44338aa86b1f711534e7aff2dc77626e2632f790a73ed90ed8af9da2bf7067", 84265), ("39d45b22a2f5f6d60ca4ee02cc1c8054de86f6a104b67fd4f6765039b3160dc9", 85579)),
    "scripts/drawio/official-renderer.ts": (("17ed1965601971df914cc9b24ea40bbc9562dc7d416acc27e32d8088136c8f2a", 7551), ("ae2d05f5df65ebb4bb07c684938dc9341bbedd670a50a51acf185d701853cea2", 5177)),
    "scripts/quality/owned-validation-contract.ts": (("c3ec88e882c759907f8f2ce69e9556a4fcdd94cdba6c45044e07fd745b13d33d", 218924), ("bea812c143b520f502c1d02840ad3d8d0233ae4016856adf5268df5cdd21e34b", 220172)),
    "scripts/quality/owned-validation-contract_test.ts": (("4b5c0fe741e31c8b10d366804f957e63211e0b0e7ecfff782aee57d2fd424a4e", 256387), ("d3a1199e399a20562d90b0e5e614e1b4491319b5073a91e4970570fe2deaedc3", 257191)),
    "scripts/release/html_performance_host_load_validation.py": (("80b59b6d1fb10ba7953e2f598bed2928483a8ee50aea09ae1992796f6239b87a", 10040), ("50c1fd0439f46472bb789865ecfd83714f6feaaaa8c882521880dab6710b3659", 10112)),
    "scripts/release/produce_html_performance_evidence.py": (("bffd5b7781ea1650185d2756a90c4c7350d7708726d7482cf6fff397c4b14aa8", 252854), ("80ded11e1b2984635cd455aa55dd926eefbbd03759d8c9eccd719dc16bfd7d45", 254521)),
    "scripts/release/produce_html_performance_evidence_test.py": (("7ff9328bebff71189ca1c32719923d50688665b88e284f0a2c4d16ff4c216cad", 292734), ("ea9484f7714c5279d7f8880fb4a499e4fd24fb8b7fa7818b227dd5075cdf9cc9", 295024)),
}


# 凍結済み依存を維持する公開前検査の変更。計測プログラムと受入判定は維持する。
FROZEN_RELEASE_PREFLIGHT_CHANGES: dict[str, tuple[tuple[str, int], tuple[str, int]]] = {
    "scripts/release/verify_dependency_freshness.py": (
        ("0b16e432a30e4cba011e4b6ce51d87868909a76b3160c13e19ab172d0c07398f", 60302),
        ("aa43d6b0413f7afe92e2ebe036299c41adad1aeaa3732ba6a233a791ad689da2", 62579),
    ),
    "scripts/release/verify_dependency_freshness_test.py": (
        ("1f722913d873e65b6116a0bac56731c0efdedcdcea17cd582d40f05ecdf252e5", 76536),
        ("03a4e4df3a5e55b99281868baf9a81001a23ca634d945632e9a6c80df7c8f36c", 79599),
    ),
    "scripts/release/html_performance_source_reuse_test.py": (
        ("056f2a9087dc2d353d984d6d5b03fb11e5d9afcc8a0702902f6bd32feaee7420", 72516),
        ("eecbf9ed1571279b9ed7b3d1cb256a5df3f9a53b7c1ee362b2794ebc6ed360c3", 73390),
    ),
    "scripts/release/verify_html_performance_evidence.py": (
        ("ef78d030e341b1c74681e60b020c581bebc3999257d043429967aae0d5ab0fbc", 281025),
        ("84dad2af6ba8e85795536902e1e3ac1d91e961b8c8d6e6f8395b5398f9b65757", 281094),
    ),
    "scripts/release/html_performance_reuse_entry_test.py": (
        ("06be7d060ee3ff06ffa187b4575fbdbdbd42d0d16de8877f4b0452eceabc5695", 9222),
        ("56c6c35424332fa98bfabdf8fc38c357d50c8b336fb3b0666857b68038b1aeae", 10188),
    ),
    "Justfile": (
        ("ffc9f8dec7c6e6dbf2748d99aca8c894156b2aa31f99bee28d0809e4cf90fd4d", 87389),
        ("03c3749c366a3bbc349690c5854123a47a8dd6da5f5c8b630e91402447382ce3", 87906),
    ),
    "scripts/release/test_packaged_runtime.py": (
        ("8cd9fb8aebca4a26926f9dcae9ea1793270afa8096f3c60aad3b99d39258dcc1", 11685),
        ("159c5704233917083ffb438697486b2d9fe92d4e2fec24840d49cef652909272", 14303),
    ),
    "scripts/release/test_packaged_runtime_test.py": (
        ("ff543ae2ad1442606b3cfa4280c2438c8fb98fa8541c4620929753e3826235be", 7010),
        ("b40e3405d5c9f9e23e1c8ffcc57a4ef3b26d92b15258baca32222886faca0523", 8781),
    ),
    "scripts/release/release_workflow_contract_test.py": (
        ("e5c9c9380b0529688bd3c155afe28bd414b70901ed16bb0473d801da7fdae1ce", 57715),
        ("0568acddc4fb26d0360e218ac22c4d312403fe23a596160d88879f2e9c278c66", 58875),
    ),
    "scripts/release/verify_completed_release_context.py": (
        ("2731ceb1db850a7af3bb6370253df76bac71722c7fec6ba6df5a5faec47092c1", 15766),
        ("1d2ee085e688ad71fad7e69dd9e55b442f10336fb4c5945834a913568011ad8b", 15869),
    ),
    "scripts/release/verify_completed_release_context_test.py": (
        ("55475198936a58997e908897f804882e70ba27a9e7091efb295215be2f6b7f64", 23859),
        ("18f74bb49035f76ee7068a8557f2c867a63a4a57b3d62d2e9c8d419eaaa1d0e0", 24198),
    ),
    "scripts/release/local_macos_workflow_contract_test.py": (
        ("c6b4cc6bfb0e77cdcdb39a86c81179c0eba0c7c0332333bcb79efc2ce4af2e9f", 22757),
        ("f8bfaee0ee5f54b378c9b98f1143d10ae56313accf463e0d2725c2c63f3cbd4c", 23158),
    ),
    "scripts/release/native_coverage_local_context.py": (
        ("2f8e966c2707bf3fdfecb60e46f5a0cccec671a2a47a96d9e8ca3d59db1d1e73", 36551),
        ("6d56996d7f48092603897817268665d623257210b68dd2dc4cdaa6da0152ba2f", 36745),
    ),
    "scripts/release/native_coverage_local_context_test.py": (
        ("fb475e0ac8ae8674513a94ef871c997fd0903c5e080d78b6700197b8b3780628", 36778),
        ("abe52d859bd181a93e47f648d0f102b8923e8ec6ff5faa79601c54eee016e7c6", 37669),
    ),
}
FROZEN_RELEASE_MEASURED_HEAD = "7588c71764c2a7002b67037dc244bb15e0ca316a"
FROZEN_RELEASE_TARGET_GATE = "scripts/release/verify-release-target.py"
