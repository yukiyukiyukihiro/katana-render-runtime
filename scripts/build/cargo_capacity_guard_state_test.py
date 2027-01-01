from __future__ import annotations
import unittest
import capacity_schema_cases_factory_measurement as factory_measurement
import capacity_schema_cases_policy_reference as policy_reference


class CapacityStateSchemaTest(
    factory_measurement.FactoryMeasurementCases,
    policy_reference.PolicyReferenceCases,
):
    pass


if __name__ == "__main__":
    unittest.main()
