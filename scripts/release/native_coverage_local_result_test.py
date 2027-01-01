from __future__ import annotations
import unittest
import native_coverage_local_result_cases_source_inputs as source_inputs
import native_coverage_local_result_cases_receipt_binds as receipt_binds
import native_coverage_local_result_cases_begin_performance as begin_performance
import native_coverage_local_result_cases_collection_receipt as collection_receipt
import native_coverage_local_result_cases_receipt_collection as receipt_collection
import native_coverage_local_result_cases_producer_unknown as producer_unknown


class NativeCoverageLocalResultTests(
    source_inputs.SourceInputsCases,
    receipt_binds.ReceiptBindsCases,
    begin_performance.BeginPerformanceCases,
    collection_receipt.CollectionReceiptCases,
    receipt_collection.ReceiptCollectionCases,
    producer_unknown.ProducerUnknownCases,
):
    pass


if __name__ == "__main__":
    unittest.main()
