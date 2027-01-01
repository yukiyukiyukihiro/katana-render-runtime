// 実producerの欠落を補完せず、保存済みrawbytesを拒否する回帰として固定する。
export const capturedActualCapacity = [
  {
    phase: "before",
    raw: '{\n  "actual_removed_bytes": 0,\n  "baseline_bytes": 2363047936,\n  "baseline_eligible": false,\n  "cleanup_status": "not-needed",\n  "current_bytes": 4597989376,\n  "factor": 2.0,\n  "metric": "unique-inode-allocated-bytes",\n  "metric_version": 1,\n  "over_capacity": false,\n  "post_clean_bytes": null,\n  "remaining_over_capacity": false,\n  "removed": [],\n  "state": "/Users/hiroyuki_furuno/works/private/katana-render-runtime/tmp/.cargo-capacity-guard.json",\n  "target": "/Users/hiroyuki_furuno/works/private/katana-render-runtime/target",\n  "threshold_bytes": 4726095872.0\n}\n',
    sha256: "9b48d747aa3278f36e160b2c3aa3bd372be5fa663e0c4d629df39914647ef8a4",
    size: 570,
  },
  {
    phase: "after",
    raw: '{\n  "baseline_bytes": 2363047936,\n  "current_bytes": 4597989376,\n  "factor": 2.0,\n  "metric": "unique-inode-allocated-bytes",\n  "metric_version": 1,\n  "over_capacity": false,\n  "state": "/Users/hiroyuki_furuno/works/private/katana-render-runtime/tmp/.cargo-capacity-guard.json",\n  "target": "/Users/hiroyuki_furuno/works/private/katana-render-runtime/target",\n  "threshold_bytes": 4726095872.0\n}\n',
    sha256: "d5124ec99656dd96958a346cd32717d1740ce4dadab4963b7805e2ff6b7a85db",
    size: 396,
  },
] as const;
