// SPDX-License-Identifier: BSD-2-Clause-Patent
// HARD GATE, unchanged in effect from display-d1-glue-20261211.
// Public-source audit 2026-12-11 (see ../abi-table.json): of the 24
// display/request/notify offsets, public XNU (xnu-12377.121.6 and
// xnu-8796.101.5 tars in hand) and the pinned public UniXNU display
// source determine 0. The private class header is absent from both XNU
// tars; the upstream source includes a missing generated header and
// names constants without supplying their values. No value is guessed,
// copied from a fixture, or taken from a closed binary.
#pragma once
#error "yudi display ABI: public sources determine 0/24 offsets; instance_size, diversity and slot targets also unsupplied -- refusing to build"
