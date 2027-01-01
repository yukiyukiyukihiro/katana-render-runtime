from __future__ import annotations




_REVIEWED_TRANSFERS = {
    "scripts/release/local_macos_evidence.py": (
        "de2b7db8aa2e1b2469a79819aed9063f6c46fdfffd8466ed7a744984a63b9d9d",
        "78ae5f111e5d7774fee2cb7e5fba6a255b74720265e6fe0de5480bb71168c1a3"),
    "scripts/quality/owned-validation-contract.ts": (
        "68a287400d2f7c8427d44c7be565d9b8ed38153e1c76d117ad29b6cdb167ba95",
        frozenset({"c3ec88e882c759907f8f2ce69e9556a4fcdd94cdba6c45044e07fd745b13d33d",
                   "bea812c143b520f502c1d02840ad3d8d0233ae4016856adf5268df5cdd21e34b"})),
    "scripts/quality/owned-validation-contract_test.ts": (
        "38f60e211b50840f47cb4372123a526e99c76e062f7cc0022155d96fc74079e2",
        frozenset({"4b5c0fe741e31c8b10d366804f957e63211e0b0e7ecfff782aee57d2fd424a4e",
                   "d3a1199e399a20562d90b0e5e614e1b4491319b5073a91e4970570fe2deaedc3"})),
    "scripts/release/html_performance_reuse_entry_test.py": (
        "6b0518f9992ac91d7fc541cbbfc2563bbfc19095f1d00dcf4600dd9361c4d036",
        "ef435de25b26fefabcb2e3e3b627633b539dd6fa473e7f493a6e4bef13348e73"),
    "scripts/release/html_performance_source_reuse_test.py": (
        "bc44642c01d96526490a2ba97bce9b66bd354c942851d2ce772071b3416f8304",
        frozenset({"81a7db4b3307e566f0e0eb59448248aec60d49430ab76e6d9b123eed9727996e",
                   "49cc989141f481b7d9e522265d4ebd3c70e7f6ac4f2b98ca36ec187b3a0a3351",
                   "5000e614d0690eaa50a1ffc0c3b1089c9fcf3b8ca13a71ea4bd8c3ea55fd128d",
                   "56ad9f0eaf412507fe4b6a9325931f3cebe47e385df5d117963407c4c6a88bba",
                   "7420dbdd9dc22f325bbaa756ee49ba9a5e08db58761b459b7873463ca47cebf9",
                   "8dcddecb1bbb303590ba7ead09c870c1424cfdaf46e93ac2c631dddae1564931",
                   "0a4069d980a508ff27e1b9853db092ca4dd8fe5e3a3b90c9c029bd550130f6d9",
                   "42fe5276c8fe9f36066218e4859942308141de39dfb0e6428703619787ff40e6",
                   "f07cc35c9e42f2c711e8e4a43dbcf1c9770124728d1b76338b6449cd7aefb147",
                   "994934a37600f9b902eb03a8093a02c370b3abe622aa56ea5b3ec8f48b6a66e3",
                   "6b055a8a3697a99e5ab78653de7c51a4031730a111134b0781cdd3245c5c03ef"})),
    "scripts/release/html_performance_epoch_reuse.py": (
        "33a05103fc5100c7eb2e9d10368785c8ab20e6f8308ddc53f0ae95f63c573f1c",
        frozenset({"3f50599d284dbe593bb9a1cf02d0fdd633647eb61a3f6be7867b8308d72de3c7",
                   "958c35a3b8a4e515b42ff45eff5c4019e9d7bb0dc3542e8391ee90151ccb0126",
                   "9d537223772252ff9aa6cd43988381cbf79c345a37961c0a842224dbf63c33cd"})),
    "scripts/release/html_performance_epoch_reuse_test.py": (
        "7af8025db42ec26ab39c0d62eee8423d38d7632f465c431c07553e33bca18a73",
        frozenset({"fffb60fd613de735c238bbc0357711b94aa5c330dc3f10b1ac5e0e15d6f4d938",
                   "4acee7faa80a46fa2b150a2f17b354967eac7a3b354f465ddae3d53118947dae"})),
    "scripts/release/html_performance_host_load_validation.py": (
        "eaf150043f1361b9a5d75ee5eb4f6348c6541564c1299a091265f446cd445f74",
        frozenset({"546885df19bbaf8d40b6428af6dcbece6c4ba59c7f73f5bb4aa7ec72a0339269",
                   "80b59b6d1fb10ba7953e2f598bed2928483a8ee50aea09ae1992796f6239b87a",
                   "50c1fd0439f46472bb789865ecfd83714f6feaaaa8c882521880dab6710b3659",
                   "81ca438ccce28208836dd811438ce81ef27961fe289051110750d1403f2069c5",
                   "289cb02b3c0bbb68db26d76857f97b6cc2d967bc566ad0f80de6a502b9acc700",
                   "506a9d3f807144d16e49eb3ab66d938d5795096cf0218df47308f788d449e484",
                   "5002ba1bd630e232a95f799734775aba293fac2410e605fc78b6c618a939f39d"})),
    "scripts/release/html_performance_host_load_validation_test.py": (
        "977394a86e45b307f9939a952aa6ef66d3cf770154564794d7196036aa6c2497",
        frozenset({"a550c3e89979dda00597eb3497bf627c793a8a5228c88bc740976526ad70aa66",
                   "fee51a18a8da4d4ae389ce9d2a03519b392f60ec03a661567bc3a58cd0c920f1",
                   "bbf598af312742ad33a5585d7b6c800712b48797770858223f2ad274c8ac5239",
                   "0f21f8e498358bc151949060099ca8680d3d84b14eeb7221b834b345452a464a"})),
    "scripts/release/produce_html_performance_evidence.py": (
        "d4d85ae7e2120e3720ef31afe6a7228011385d0267ec770060e68f606e21388e",
        frozenset({"490233a4797d9690f7393000cfeda1ceb4d806e1a7df2c588bbb300d8cc1dae5",
                   "bffd5b7781ea1650185d2756a90c4c7350d7708726d7482cf6fff397c4b14aa8",
                   "80ded11e1b2984635cd455aa55dd926eefbbd03759d8c9eccd719dc16bfd7d45",
                   "5b5c62c6ec147f0ed9a541c6eb9d07a883cb3ad90d75eb71bc5b6d8f7750e08c",
                   "a2b967f5b5ce92ec9ed3c6fcc066f68f3e4ae25db1d43de3948a3b9f7786e816",
                   "b8e3fdbc94a9f397051a1268060efb1f0ffe1604e2f0adda0f89afa779bdb359"})),
    "scripts/release/produce_html_performance_evidence_test.py": (
        "1ed2ab04cc2fccc6674b0eb565e097d9df37d44ca66d5b6fc70e12d7583e2fe2",
        frozenset({"52f4b3cb14c379b5fb3c260d170b10024d30377bf63ad33b4084a8fc3137db9b",
                   "f519cb6810e911a59c5eb0ca3b41ba410aa0d98ed9cc23e600822b4d38ab51ed",
                   "7ff9328bebff71189ca1c32719923d50688665b88e284f0a2c4d16ff4c216cad",
                   "ea9484f7714c5279d7f8880fb4a499e4fd24fb8b7fa7818b227dd5075cdf9cc9",
                   "84393cc63ad448a3c4d561d2c49967cc993ea59ac14d41aeb6cb6bbb603fc074",
                   "561775468b65b6b0d741a14cb494d8cbb7d6e015c36783ad59e688a628f65c9a"})),
    "scripts/release/verify_html_performance_evidence.py": (
        "d9d93a641fd5e5dc4db5a0135cffa2073c84f34da132cedfb9821dace49a59aa",
        frozenset({"71fa1bc5e34a3d9432d2923d14e0967f7ae2d6e5f879941eb3f858668b1da86e",
                   "5eb3892fb7d508586f43fe62df8ecfd603e3fb540af442a8abb6ceccc7e022c2",
                   "30a772d8b1488a764185ab0761afb555cd65d798a2696674dde0821465ce4f83",
                   "ee23eb6dbd56ca3dcd6ae00b4f79a69675b6ec9cd408b7158d16f1ded88d4d60",
                   "630cb08266eb1b24b249bf295b3591cbe87da9529e6f770ce600715ad93ab656",
                   "04dc3d5e4d44f239c4bf1e664273d8ad0b4fcd22bb50591bed2535b6d36c9aef",
                   "65beb54c881365eafb607d9ced7f345f6fdc63221386bd16dc403e3a8b835fd2",
                   "610b1005cca73b8b3a8242e6b3219db65d0526225ae7cc5fb56032bcd8b0f151"})),
    "scripts/release/verify_html_performance_evidence_test.py": (
        "9f423f9edbd3fa5ef2a0f1fd1d28a2d2a61f968498650f65dd3f0e5f323be4b3",
        frozenset({"953044024351425627b8798fcbbc3d5f9216ac49d78e7c63075cd034536584e0",
                   "2daf590b500a480c83615bdb436a57c77834546a183c77638d89f2d8a74a20c7",
                   "91c7380a5516b550acfeffbbc165bb8e5b1c5480c14e4beff11609fd4898ebe5",
                   "ee5f14f317dc8856250f217d4670a520b6759b299424a8a00ee0738eca18bb75",
                   "095ccaa79b72cb540d37e8ec24e77937a67b539be074a3e019edee27aaac22f3",
                   "30f00fa2d26a68c4ed95bac4fb7624864fa2588914da65abf606c91fefbfff97",
                   "aa3211d3807addbacad8290e5724f46302f9a72451a96732b3cf070fe241c899",
                   "f611152e79c7c499f9b34744d0fd9c8343b58c096cbc2c51a542f3dbbaaf19eb",
                   "8da0a7fe5651eaa8cfd22576dbac68c725157931d2a4e06ae619fec948aa1840"})),
}
