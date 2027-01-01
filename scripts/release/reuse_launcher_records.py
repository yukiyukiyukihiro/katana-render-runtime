from __future__ import annotations

from reuse_validation_changes import VALIDATION_COHORT_CHANGES


_JUST_LAUNCHER_CHANGES = {
    "Justfile": (("1ddc7e15691a169667301c09896879df62142bf264e7a6b3c18b39a206c42b22", 85605),
        ("b0b8129c75f5f2da37b1fca70625a4d123c4185a7928fddea65036810097a0da", 85756)),
    "scripts/html/harness-contract-graph.ts": (("a514eac95f19c08d01eff4a65181e9079a3646f1e4d88a1b15946e375f8a9291", 197561),
        ("9f7e80b6007edf1b1d2c32e43478805779ca80a1d698732726e72a56bdabb86b", 197904)),
    "scripts/html/harness-contract_test.ts": (("731937522cdeb18769b038f760aef65d7b2bd10dbb29698385753dabefd1442d", 264923),
        ("6ee0ee3a528be4e1300498356964bd8226499256bba5f71a1fa4c9c3e4dd6269", 266949)),
    "scripts/mermaid/native-cli-managed-build-input-test-fixture.ts": (("071ed9ccaeb01df5d409fb61d01e98c9582897604b69596df222d872a750c2b4", 12580),
        ("5e95a724320af262f12babb8cd6886e529dfe222cd66e63cdbd5cfc9c9ef9f7b", 13630)),
    "scripts/mermaid/native-cli-managed-build-schema.ts": (("c8d92904803968c542a75ae9c520aaa948dd5e1b6d3dde7c54d08667bd44d02f", 7835),
        ("562f53afb924ca81acb367eed22bb441680aa336a7e15058a163dbba47d67d6e", 7982)),
    "scripts/mermaid/native-cli-managed-build-test-fixture.ts": (("37600a6eb713c062dde2521a23652f0e714e649222a1e13285de842b421a778a", 15036),
        ("db45ddd958784813c84f937630088e3b2c9b524122d3f40be01c37d14c739358", 16112)),
    "scripts/mermaid/native-cli-managed-build.ts": (("fc37d9ce83950f0d5596ca9e5b7f68ec14b83aec48c616e5de735130acb799c9", 11693),
        ("272e649de81bc2da8e6e4576ca32d249d4da1dff813a49020f1e3d68f551724b", 13999)),
    "scripts/mermaid/native-cli-managed-cargo.ts": (("1b78df712dd3bf87ccdebfd5faf8bece9abc0499a3af66a10e6d7394066ed74e", 20334),
        ("438b7e29486622020d61c368ea9ea29a67f8182be41792ef10748824bfa7ca50", 20358)),
    "scripts/mermaid/native-cli-managed-input-schema.ts": (("915e8bef83d7134a7e8df4ba4e0bb822d17735fd99d82bf67a169678d35dad8a", 4642),
        ("7c38a0d21d23a20fa91e5ab6ce4b62526519b3f51f3810be2765ba47c44660f1", 5613)),
    "scripts/mermaid/native-cli-managed-inputs.ts": (("b4cfeb9e28d0883081aef021eaf60dce60fcdef832c6af280d65b9911d342cd8", 7812),
        ("2e95e77675af9f26f2f53fd2c2a63f1b9e296fd42c7854666304627a1d82f882", 9205)),
    "scripts/mermaid/native_cli_build_bindings.py": (("4cc205fcc4869aead7ee63bf6bb911ad1f23858082f8787c390155dc9092b18b", 15900),
        ("997d9114d2f6faa3e753193d8b7fae04a57b8bb84146fde6e769692475fda3c3", 19203)),
    "scripts/mermaid/native_cli_build_producer_test.py": (("905d0f05094c416e684d344a1888deb107851651ec41b3ee4ce747940e3a62a5", 37118),
        ("8ab429d6b676153745f5a3e2b75a43b3f0171e7a68b721caae84ce72c1cb83d6", 40840)),
    "scripts/mermaid/native_cli_managed_build_reader_test.ts": (("11379abd45fdf80c7bdb487998cd8e51866620b8230d1f37cdd821530504d288", 33628),
        ("2434d0a53edc15f013636b3bb5a66b6cf7769c2e2a9253470849bb01344156da", 36985)),
    "scripts/mermaid/produce_native_cli_build_receipt.py": (("c5e346bb8bd2a36af6d36d6162555e377487c8f2a0134edd158dedc870f05743", 20268),
        ("6e9be36f90e0209b2fea288d9dc4462ef77cb6777c3e3df5b36e6bc7f8c5dee4", 20454)),
    "scripts/runtime-bundles/runtime-rust-facts-host-freshness_test.ts": (("4670b3578bd3d564e11d02bb4f514339ef990866c9e18fa8bd99d9c9ac99660f", 9119),
        ("817542ee4958eea7663550e11eef7cc757cccedf5355a217cf44cbeaaee579a0", 12068)),
    "scripts/runtime-bundles/runtime-rust-facts-host-inputs.ts": (("b053cfa3fb85a4de1bf761bd7dca39e36028bec15aa7a319ddb25340424bed32", 7599),
        ("b3b2d25b69b7df09eecf41d196a278025c435251eb66966d64e2937d2bc16bab", 9334)),
    "scripts/runtime-bundles/runtime-rust-facts-host-protocol.ts": (("ffe16c0ef5e50ec1b0573adb228f3a8151df2eeb5c0c890df6918533e359ce81", 14567),
        ("6fc68ddc1487baa396454c263f3a6de79fe759550fc0be356dfb1288d18b6aed", 14811)),
    "scripts/runtime-bundles/runtime-rust-facts-host.ts": (("a47f6005ab71db0027b888683973fa0c5fba0620eb209b7bff813381e4c31e08", 15040),
        ("ce45d76d1b8159cef32a671b5572a27fb7304bdd08904984903e7a6e57e0e8ba", 15585)),
    "scripts/runtime-bundles/runtime-rust-facts-host_test.ts": (("4837857c9dfe95b350d65592bd11d6117a5891f37a877927adbc88f5b44bdf22", 20282),
        ("edbac16de7851e51ceed681f4c2723874641ec557679dc03f06e77c0aa455000", 20436)),
}


_FACT_CACHE_CHANGES = {
    "scripts/release/verify_html_performance_evidence.py": (
        ("04dc3d5e4d44f239c4bf1e664273d8ad0b4fcd22bb50591bed2535b6d36c9aef", 250526),
        ("65beb54c881365eafb607d9ced7f345f6fdc63221386bd16dc403e3a8b835fd2", 250579)),
    "scripts/release/verify_html_performance_evidence_test.py": (
        ("30f00fa2d26a68c4ed95bac4fb7624864fa2588914da65abf606c91fefbfff97", 255806),
        ("aa3211d3807addbacad8290e5724f46302f9a72451a96732b3cf070fe241c899", 256885)),
    "scripts/release/html_performance_source_reuse_test.py": (
        ("49cc989141f481b7d9e522265d4ebd3c70e7f6ac4f2b98ca36ec187b3a0a3351", 22385),
        ("5000e614d0690eaa50a1ffc0c3b1089c9fcf3b8ca13a71ea4bd8c3ea55fd128d", 25819)),
}


_REVIEWED_PROGRAM_CHANGES = {
    "scripts/release/verify_html_performance_evidence.py": (
        frozenset({("630cb08266eb1b24b249bf295b3591cbe87da9529e6f770ce600715ad93ab656", 249838),
                   _FACT_CACHE_CHANGES["scripts/release/verify_html_performance_evidence.py"][0],
                   _FACT_CACHE_CHANGES["scripts/release/verify_html_performance_evidence.py"][1]}),
        ("610b1005cca73b8b3a8242e6b3219db65d0526225ae7cc5fb56032bcd8b0f151", 252718)),
    "scripts/release/verify_html_performance_evidence_test.py": (
        frozenset({("ee5f14f317dc8856250f217d4670a520b6759b299424a8a00ee0738eca18bb75", 250692),
                   _FACT_CACHE_CHANGES["scripts/release/verify_html_performance_evidence_test.py"][0],
                   _FACT_CACHE_CHANGES["scripts/release/verify_html_performance_evidence_test.py"][1]}),
        ("f611152e79c7c499f9b34744d0fd9c8343b58c096cbc2c51a542f3dbbaaf19eb", 262050)),
    "scripts/release/produce_html_performance_evidence.py": (
        frozenset({VALIDATION_COHORT_CHANGES["scripts/release/produce_html_performance_evidence.py"][0],
                   VALIDATION_COHORT_CHANGES["scripts/release/produce_html_performance_evidence.py"][1],
                   ("5b5c62c6ec147f0ed9a541c6eb9d07a883cb3ad90d75eb71bc5b6d8f7750e08c", 254729)}),
        ("a2b967f5b5ce92ec9ed3c6fcc066f68f3e4ae25db1d43de3948a3b9f7786e816", 254802)),
    "scripts/release/produce_html_performance_evidence_test.py": (
        frozenset({VALIDATION_COHORT_CHANGES["scripts/release/produce_html_performance_evidence_test.py"][0],
                   VALIDATION_COHORT_CHANGES["scripts/release/produce_html_performance_evidence_test.py"][1]}),
        ("84393cc63ad448a3c4d561d2c49967cc993ea59ac14d41aeb6cb6bbb603fc074", 297811)),
    "scripts/release/html_performance_host_load_validation.py": (
        frozenset({VALIDATION_COHORT_CHANGES["scripts/release/html_performance_host_load_validation.py"][0],
                   VALIDATION_COHORT_CHANGES["scripts/release/html_performance_host_load_validation.py"][1],
                   ("81ca438ccce28208836dd811438ce81ef27961fe289051110750d1403f2069c5", 10184)}),
        ("289cb02b3c0bbb68db26d76857f97b6cc2d967bc566ad0f80de6a502b9acc700", 10256)),
    "scripts/release/html_performance_host_load_validation_test.py": (
        frozenset({("fee51a18a8da4d4ae389ce9d2a03519b392f60ec03a661567bc3a58cd0c920f1", 14399)}),
        ("bbf598af312742ad33a5585d7b6c800712b48797770858223f2ad274c8ac5239", 14479)),
    "scripts/release/html_performance_source_reuse_test.py": (
        frozenset({("49cc989141f481b7d9e522265d4ebd3c70e7f6ac4f2b98ca36ec187b3a0a3351", 22385),
                   ("56ad9f0eaf412507fe4b6a9325931f3cebe47e385df5d117963407c4c6a88bba", 24025),
                   ("5000e614d0690eaa50a1ffc0c3b1089c9fcf3b8ca13a71ea4bd8c3ea55fd128d", 25819),
                   ("7420dbdd9dc22f325bbaa756ee49ba9a5e08db58761b459b7873463ca47cebf9", 26057),
                   ("8dcddecb1bbb303590ba7ead09c870c1424cfdaf46e93ac2c631dddae1564931", 26691)}),
        ("0a4069d980a508ff27e1b9853db092ca4dd8fe5e3a3b90c9c029bd550130f6d9", 28015)),
}


_BUDGET_TARGETS = {
    "scripts/release/produce_html_performance_evidence.py":
        ("b8e3fdbc94a9f397051a1268060efb1f0ffe1604e2f0adda0f89afa779bdb359", 255681),
    "scripts/release/produce_html_performance_evidence_test.py":
        ("561775468b65b6b0d741a14cb494d8cbb7d6e015c36783ad59e688a628f65c9a", 299581),
    "scripts/release/html_performance_host_load_validation.py":
        ("506a9d3f807144d16e49eb3ab66d938d5795096cf0218df47308f788d449e484", 10328),
    "scripts/release/html_performance_host_load_validation_test.py":
        ("0f21f8e498358bc151949060099ca8680d3d84b14eeb7221b834b345452a464a", 14559),
    "scripts/release/html_performance_source_reuse_test.py":
        ("42fe5276c8fe9f36066218e4859942308141de39dfb0e6428703619787ff40e6", 29428),
}
