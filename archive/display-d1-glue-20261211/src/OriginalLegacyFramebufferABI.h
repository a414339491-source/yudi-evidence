// SPDX-License-Identifier: BSD-2-Clause-Patent
// HARD GATE -- this is intentionally NOT an ABI header.
//
// D1a (c-d1a-report.txt) established, for the local 26C5035r collection:
//   bindings 20/20; 483 slots; diversity 479/483 (slots 318/320/361/362
//   unresolved parent-vs-Legacy); slot targets 215/483 with kernel-member
//   targets 0/268; display/request/notify offsets verifiable 0/24;
//   instance_size unverified; cancelSwapsAfterTimeout is pure locally but
//   its fixture prototype is not marked =0.
// Therefore no offset, instance size, diversity value, or slot target is
// written here, and none may be copied from the sheng fixture or extracted
// into an embedded address table. Replace this file only with a header
// produced by a compliant, independently evidenced route and accepted by
// tools/abi_gate.py against a complete attestation (see ABI-ROUTE.md).
#pragma once
#error "yudi D1 ABI unverified: 24 offsets + instance_size 0 evidence, kernel slot targets 0/268, 4 diversity slots unresolved -- refusing to build NativeLegacyDisplay"
