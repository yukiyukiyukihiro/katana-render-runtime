from __future__ import annotations




_FORMAT_CHANGES = {
    "scripts/release/verify_html_performance_evidence_test.py": (
        {("f611152e79c7c499f9b34744d0fd9c8343b58c096cbc2c51a542f3dbbaaf19eb", 262050)},
        ("8da0a7fe5651eaa8cfd22576dbac68c725157931d2a4e06ae619fec948aa1840", 264751)),
    "scripts/release/html_performance_epoch_reuse.py": (
        {("3f50599d284dbe593bb9a1cf02d0fdd633647eb61a3f6be7867b8308d72de3c7", 19278),
         ("958c35a3b8a4e515b42ff45eff5c4019e9d7bb0dc3542e8391ee90151ccb0126", 19876)},
        ("9d537223772252ff9aa6cd43988381cbf79c345a37961c0a842224dbf63c33cd", 20072)),
    "scripts/release/html_performance_epoch_reuse_test.py": (
        {("7af8025db42ec26ab39c0d62eee8423d38d7632f465c431c07553e33bca18a73", 21105),
         ("fffb60fd613de735c238bbc0357711b94aa5c330dc3f10b1ac5e0e15d6f4d938", 23028)},
        ("4acee7faa80a46fa2b150a2f17b354967eac7a3b354f465ddae3d53118947dae", 24339)),
    "scripts/release/html_performance_source_reuse_test.py": (
        {("0a4069d980a508ff27e1b9853db092ca4dd8fe5e3a3b90c9c029bd550130f6d9", 28015),
         ("42fe5276c8fe9f36066218e4859942308141de39dfb0e6428703619787ff40e6", 29428)},
        ("f07cc35c9e42f2c711e8e4a43dbcf1c9770124728d1b76338b6449cd7aefb147", 32633)),
}


_PROMOTION_CHANGES = {
    "scripts/release/html_performance_promotion.py": (
        ("8aa8615182f51bcdf53ceecf2301579d4222794c0102298a26c82a92cdc8ed6c", 18397),
        ("0459e7f4f51768f98149e6b47fa04d5a859f663a8d18e584f505c83aa6b0d4ef", 18952)),
    "scripts/release/html_performance_promotion_test.py": (
        ("3407e354b940fabc6288c3c21c034381358e91d14497519fd282e4dbc79b5b37", 13310),
        ("ccf04c8bb03a673e5cd688cfac9f195afc64af1d5b8c078f2228157f128ee0eb", 15430)),
}


_COHORT_PREDECESSORS = {
    "scripts/release/verify_html_performance_evidence.py":
        ("630cb08266eb1b24b249bf295b3591cbe87da9529e6f770ce600715ad93ab656", 249838),
    "scripts/release/verify_html_performance_evidence_test.py":
        ("ee5f14f317dc8856250f217d4670a520b6759b299424a8a00ee0738eca18bb75", 250692),
}


_TEST_CHANGES = {
    "scripts/release/verify_html_performance_evidence.py": (
        ("630cb08266eb1b24b249bf295b3591cbe87da9529e6f770ce600715ad93ab656", 249838),
        ("04dc3d5e4d44f239c4bf1e664273d8ad0b4fcd22bb50591bed2535b6d36c9aef", 250526)),
    "scripts/release/html_performance_epoch_reuse.py": (
        ("3f50599d284dbe593bb9a1cf02d0fdd633647eb61a3f6be7867b8308d72de3c7", 19278),
        ("958c35a3b8a4e515b42ff45eff5c4019e9d7bb0dc3542e8391ee90151ccb0126", 19876)),
    "scripts/release/verify_html_performance_evidence_test.py": (
        ("ee5f14f317dc8856250f217d4670a520b6759b299424a8a00ee0738eca18bb75", 250692),
        ("30f00fa2d26a68c4ed95bac4fb7624864fa2588914da65abf606c91fefbfff97", 255806)),
    "scripts/release/html_performance_epoch_reuse_test.py": (
        ("7af8025db42ec26ab39c0d62eee8423d38d7632f465c431c07553e33bca18a73", 21105),
        ("fffb60fd613de735c238bbc0357711b94aa5c330dc3f10b1ac5e0e15d6f4d938", 23028)),
}
