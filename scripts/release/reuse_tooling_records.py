from __future__ import annotations




_RELEASE_TOOLING_PAIRS = {
    "crates/katana-render-runtime/Cargo.toml": (
        "8c490a3bf10827f4dc8a40aae6689584eb87634cc4fb9a6b988af6357a36c8ff",
        "0bf615e0716a0c5f33281b0550b29f24e5e3dbb0d6fb15ac0f174ff91b2b8b79"),
    "biome.json": (
        "05c126306e2458e596d5f79357439885f9800d58123a047ed6b706cd8a7c75e3",
        "cf4f78df9d8b5516556d008bd7abaafc57d9c5c66b50bf884023652a3c3aa420"),
    ".github/workflows/release-preflight.yml": (
        "5addb675cf64e90845f02afd1795277f4469e1e1f8e39921f5672064d83f25c7",
        "416042cb077298c23965f1e3cb135188a21f90c60ce3f7477c198a2236c396d2"),
    ".github/workflows/release.yml": (
        "712905ef42152c05d2f5046d7f0efaee6af49323ac0c1e27c75255ce50896375",
        "d51fb8971a8e8b3dc7daa4827e4fcdf0152f5eb65eac245355d80458c123d93b"),
    ".github/workflows/test-and-build.yml": (
        "a2d9d28ee271d4ee29ff89514848be5134bbb27f809e19b7faf472111a09869b",
        "704c54e3656210ed96791ab28f996ca4cf2c2299c0591082fb7ee812e6d0de73"),
    "package.json": (
        "0bc2e819ab7d2522fd59e836b7fddd97b430884da9ded25d467543e60d241107",
        "2bd43597a3245b76613897ec56dd187c4afc38dc4f9ecaef58db675bfdbddcfa"),
    "bun.lock": (
        "15cb452be9d9b0788eb887b22bd8cf7065800166e6c2f32efac5fe48986fb482",
        "a62ffe885b5e436571de07badb32cd6cee71d034bd2d5b37809d3f2e10a0c6f7"),
}


_TEST_COHORT = {
    "crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime_coverage_gap_arrow_tests.rs": (("6accdb5675d801c5b26d5f144756c80d5a0ce15fde9dc31c89dd932e2d3a8611", 4255), ("3cfc61c620818207153699b67c177aa270fa87e333ba83bcb44eff4052baf5ec", 5179)),
    "crates/katana-render-runtime/src/markdown/svg_rasterize_html_glyph_instances_tests.rs": (("aa7efda0ad82341e40b2fd8f386916c87efa6511c8378f0afa8a126b14589d11", 10669), ("6abe3020035675c95be3c11bbd2d094a0535a881de3acafdbd3bf7bde8dae536", 11310)),
    "crates/katana-render-runtime/src/markdown/svg_rasterize_text_shaping_svg_fragments_tests.rs": (("daf7b57a647213588f12531521e6f13de146e859a6973be9c46867562dd559e6", 8606), ("c60f5c8df144249ed10a9e22fcd9e79d26d24dae1699b94a5a42ba1e26cb9462", 8717)),
    "crates/katana-render-runtime/src/svg_engine_parser_boundary_tests.rs": (("9f92c836a164c23be101fefe4aa16eec851b941f486b81f73b09c001f6fb3742", 11833), ("05f6eff97360095a517e5102c89a76cdcabdd38edba797dbc7c7837abcb2742b", 11914)),
    "crates/katana-render-runtime/src/svg_engine_parser_paint_boundary_tests.rs": (("3aa06c65e76258fcd704218f632dc185cb488a2c4c09a4c47c555feedcd0b7a3", 6757), ("9ebad52e95ecb48ddd1d07c332312e683b00bc460c6929fda271d287c25cbe51", 12022)),
    "crates/katana-render-runtime/src/svg_engine_parser_shape_boundary_tests.rs": (None, ("34729a9401f9f618227a09752c0f5ba7423d3405a315b840bcbd5f491d39c877", 1683)),
    "crates/katana-render-runtime/src/svg_engine_render_compare_tests.rs": (("28cc1bf2fe975adf992ad3496fc97a79a869dd754f5a06768161683f8ba9b77d", 3214), ("20272f7c034583f7de1fed81809c1bcc2aedf716c1f75a165e9677e6114c736e", 3225)),
    "crates/katana-render-runtime/src/svg_engine_render_filter_coverage_tests.rs": (None, ("fac834f41746e67736ddf014eb0457ad00c8b4292185a924ec1956a41a1c883b", 3043)),
    "crates/katana-render-runtime/src/svg_engine_render_filter_shadow_tests.rs": (("de49038437dc0c3ba5fac3fb6f4d268a9ef3d97a3d1e503d761d221cefcffae9", 2099), ("0da7255e3c460c47da541411010c8979bee21ba0f36e7bcd4573cde9360a3663", 2175)),
    "crates/katana-render-runtime/src/svg_engine_render_marker_tests.rs": (("cfd2d5f82082d5940c55eef4961f8232504bae18245f64d1c421b65520d5d29f", 6695), ("f1a2e1aaaf7afb0c3d4eabf53d903f818a0ac1685f7d53cd68cb9923bc02e078", 8718)),
    "crates/katana-render-runtime/src/svg_engine_text_layout_spacing_tests.rs": (("1cca57085e42db7a2076285740acbdb4be4bd4e9cd516074c7d2fb38bf9fd4be", 7970), ("1e609ade23cb2add14450419b36dce7829581d8251e323d8bebd3ec1fa65def1", 9219)),
    "crates/kdr-linter/src/bin/mathjax_consumer_facts/backend_route_edge_mutations_tests.rs": (None, ("bac5187c3d7baa9529901f89e2f32f04fc2b2b373993983cc93e4eaa4cceca65", 1325)),
    "crates/kdr-linter/src/bin/mathjax_consumer_facts/backend_route_tests.rs": (("a84dd8898ab9fa7c8ab28d230bf56e64824867d61a06d11cf76cebce520a6a02", 10068), ("8e09b1cd07dbcbe085ac37030d9ec882e87c1884578c6966441201550e678b6b", 9931)),
    "crates/kdr-linter/src/bin/mathjax_consumer_facts/bundle_execution_tests.rs": (("51feaea679e8d6011d0dd8ff5d7252a39ae0eb886283b19f4e393633f610e641", 10404), ("222c96eab71e037c0919a479a0b16ccbf92b9cda36154981f8c3e2e62b1618a6", 10665)),
    "crates/kdr-linter/src/bin/mathjax_consumer_facts/mathjax_backend_shape_mutations_tests.rs": (None, ("71ca42940ad7ab3347b006fe02e5c900f2d6205bd126d6844c53c2d917cb373f", 1856)),
    "crates/kdr-linter/src/bin/mathjax_consumer_facts/mermaid_classic_resource_edge_mutations_tests.rs": (None, ("44d702e0537bd5fd810c9a7a0092833a1ef098d9642e79775afc8fc31189e756", 1699)),
    "crates/kdr-linter/src/bin/mathjax_consumer_facts/mermaid_classic_resource_tests.rs": (("985354b8899dc7fa19e74078a8bca05db06c953f7b8b450f71b5eac119cc2eb2", 10622), ("6daf1f2289f7437a34bb5dd18a5e69f5c25c76cab6decceefdbfb44e0c6c5518", 10478)),
    "crates/kdr-linter/src/bin/mathjax_consumer_facts/mermaid_render_shape_mutations_tests.rs": (None, ("346faa7c7c1cf26be5b7e466f0f83e4facce7c0cc9386485bd7505724a538522", 1777)),
    "crates/kdr-linter/src/bin/mathjax_consumer_facts/resource_snapshot_shape_mutations_tests.rs": (None, ("7cc85e6690a4a0d0e74eda026dc3d176c71c9192970e85a3f51d2c39b1ebc139", 1445)),
    "crates/kdr-linter/src/bin/mathjax_consumer_facts/runtime_v8_route_plantuml_tests.rs": (("a4b7157ec64e3b736440a07c37ed82bd8d9e02f399c665f8c3e728e793c489b8", 6464), ("c88e9f369ec3f0a8a01c3e1d402770fb32834d9875fba20ad17d322000944082", 7916)),
}


_TEST_ANCHORS = {
    "crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime.rs": ("6beaa9a5f1b2d52c87d4e34ab55e78ee2a00b57c8a992da3082ab5459300b28a", 4480),
    "crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime_tests.rs": ("91b414ac482e6f543dee80bd1828f0174bc313d31852cc24906a3b2fd2739ec7", 4658),
    "crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime_tests_block_geometry.rs": ("d27f32df71cbb09a3bd63daf2d8ab281b99d1edecd06218c87e5b82ce857b322", 2445),
    "crates/katana-render-runtime/src/markdown/mermaid_renderer/js_runtime_coverage_gap_tests.rs": ("7451561b72037373d8aebbb7b1b285a4dad4f261cdaf7337ba7c836a247836b1", 138),
    "crates/katana-render-runtime/src/markdown/svg_rasterize_html_glyph_instances.rs": ("b9fb49bdc1b6b8ec02537a4ca441bae92956d105fd68992fd883627c8f578230", 5923),
    "crates/katana-render-runtime/src/markdown/svg_rasterize_text_shaping_svg_fragments.rs": ("752c3d7daff11b21bdb5f3fd99d836772f377d0ef6abe4b46f155bf8ba290e90", 5381),
    "crates/katana-render-runtime/src/svg_engine.rs": ("c18945e539f8e6176c435ae0104b96d9b964b544d63afcdbff0d96fbb2c4bd39", 1952),
    "crates/katana-render-runtime/src/svg_engine_render_tests.rs": ("74dc29569c589fac46caa3f560d660d182c852921328d69f1eb3219a936c8040", 7098),
    "crates/katana-render-runtime/src/svg_engine_text_model_tests.rs": ("acebe5d6cbac8e9fdda49d5fc9035a11bcc47628c677a4255deccf8c95c279e3", 8403),
    "crates/katana-render-runtime/src/svg_engine_text_layout_matrix_tests.rs": ("78dd5c2a5c4fcad32db5deb9df82b186b439b30cfd7def83230025a359a6aaa1", 9114),
    "crates/katana-render-runtime/vendor/svg-engine/usvg/tree/text.rs": ("7b48f425e37fd5fa71d336f85ee0be6df0b1222143f08b18c57c10a3f2b5f307", 18938),
    "crates/kdr-linter/src/bin/mathjax_consumer_facts.rs": ("e5fd686cbf0035422d1e8a95dfe9e7b5af990b3e58d824a32caf9224a85fc43f", 6391),
    "crates/kdr-linter/src/bin/mathjax_consumer_facts/ast_linter_tests.rs": ("b3832f508a3b27c4de35ac15ffd87b3dfe9ab9fd4f312749783a7d3a641f4618", 2926),
    "crates/kdr-linter/src/bin/mathjax_consumer_facts/mermaid_classic_scripts_tests.rs": ("6303a96003a43f287579e0a4ec07f1258780aa9f62f6a18434163f101e3fe735", 9863),
    "crates/kdr-linter/src/bin/mathjax_consumer_facts/runtime_v8_route_tests.rs": ("1b11e1d66ae62827b6b676446ae8d5c593b01a08d7fa9b82ceb24c16af652ecd", 10381),
}


_SENTINELS = {
    "crates/kdr-linter/src/bin/mathjax_consumer_facts/backend_route_edge_mutations_tests.rs",
    "crates/kdr-linter/src/bin/mathjax_consumer_facts/mermaid_classic_resource_edge_mutations_tests.rs",
}
