//
// Copyright (C) 2026 Nethesis S.r.l.
// SPDX-License-Identifier: GPL-3.0-or-later
//

import { DateTimeService } from "@nethserver/ns8-ui-lib";

export const CLIENT_STATES = [
  "ok",
  "late",
  "late_admin",
  "never_seen",
  "disabled",
  "unknown",
];

// Display helpers shared by the machine list and the machine page.
export default {
  mixins: [DateTimeService],
  methods: {
    stateKind(state) {
      if (state === "ok") return "green";
      if (state === "late_admin") return "red";
      // Carbon has no yellow tag, the tag-late class paints the late state
      return "gray";
    },
    formatDateTime(value) {
      const date = new Date(value);
      return isNaN(date.getTime()) ? value : date.toLocaleString();
    },
    formatRelative(value) {
      const date = this.parseIsoDate(value);
      if (isNaN(date.getTime())) {
        return value;
      }
      return this.formatDateDistance(date, new Date(), { addSuffix: true });
    },
  },
};
