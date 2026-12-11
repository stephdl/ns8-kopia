<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <NsModal size="large" :visible="isShown" @modal-hidden="hide">
    <template slot="title">{{
      $t("clients.enrollment_title", { name: name })
    }}</template>
    <template slot="content">
      <cv-skeleton-text
        v-if="loading.getEnrollment"
        :paragraph="true"
        :line-count="5"
      />
      <NsInlineNotification
        v-if="error.getEnrollment"
        kind="error"
        :title="$t('action.get-client-enrollment')"
        :description="error.getEnrollment"
        :showCloseButton="false"
      />
      <template v-if="enrollment">
        <template v-if="enrollment.password">
          <!-- One warning for the three rules, so the command stays in view -->
          <NsInlineNotification
            kind="warning"
            :title="$t('clients.enrollment_once_title')"
            :showCloseButton="false"
            class="enrollment-warning"
          >
            <template slot="description">
              <ul class="warning-list">
                <li>{{ $t("clients.enrollment_once_description") }}</li>
                <li>
                  <strong>{{ $t("clients.enrollment_user_title") }}.</strong>
                  {{ $t("clients.enrollment_user_description") }}
                </li>
                <li>
                  <strong>{{ $t("clients.enrollment_secret_title") }}.</strong>
                  {{ $t("clients.enrollment_secret_description") }}
                </li>
              </ul>
            </template>
          </NsInlineNotification>
          <NsInlineNotification
            kind="info"
            :description="$t('clients.enrollment_intro')"
            :showCloseButton="false"
            class="enrollment-info"
          />
          <NsTabs
            :container="false"
            :aria-label="$t('clients.script_tabs')"
            class="enrollment-tabs"
          >
            <cv-tab
              v-for="(tab, index) in scriptTabs"
              :key="tab.id"
              :id="tab.id"
              :label="$t(tab.label)"
              :selected="index === 0"
            >
              <!-- Folded to a few lines: the copy button still takes the whole command -->
              <NsCodeSnippet
                :copyTooltip="$t('clients.copy')"
                :copyFeedback="$t('clients.copied')"
                :feedbackAriaLabel="$t('clients.copied')"
                :moreText="$t('clients.show_script')"
                :lessText="$t('clients.hide_script')"
                :wrapText="true"
                >{{ enrollment[tab.script] }}</NsCodeSnippet
              >
            </cv-tab>
          </NsTabs>
        </template>
        <p class="facts-caption">
          {{ $t("clients.enrollment_details_intro") }}
        </p>
        <dl class="enrollment-facts">
          <dt>{{ $t("clients.url") }}</dt>
          <dd>
            <code>{{ enrollment.url }}</code>
          </dd>
          <dt>{{ $t("clients.fingerprint") }}</dt>
          <dd>
            <code>{{ enrollment.fingerprint }}</code>
          </dd>
          <dt>{{ $t("clients.identity") }}</dt>
          <dd>
            <code>{{ enrollment.username }}@{{ enrollment.hostname }}</code>
          </dd>
        </dl>
        <NsInlineNotification
          v-if="!enrollment.password"
          kind="info"
          :description="$t('clients.enrollment_hidden_description')"
          :actionLabel="$t('clients.reset_password')"
          @action="requestReset"
          :showCloseButton="false"
          class="enrollment-hidden"
        />
      </template>
    </template>
    <template slot="secondary-button">{{ core.$t("common.close") }}</template>
  </NsModal>
</template>

<script>
import { mapState } from "vuex";
import { TaskService, UtilService } from "@nethserver/ns8-ui-lib";
import ModuleTask from "@/mixins/moduleTask";

export default {
  name: "ClientEnrollmentModal",
  mixins: [TaskService, UtilService, ModuleTask],
  data() {
    return {
      isShown: false,
      name: "",
      enrollment: null,
      scriptTabs: [
        {
          id: "tab-windows",
          label: "clients.tab_windows",
          script: "powershell",
        },
        { id: "tab-linux", label: "clients.tab_linux", script: "shell" },
        {
          id: "tab-linux-server",
          label: "clients.tab_linux_server",
          script: "server",
        },
      ],
      loading: { getEnrollment: false },
      error: { getEnrollment: "" },
    };
  },
  computed: {
    ...mapState(["instanceName", "core"]),
  },
  methods: {
    show(client, output = null) {
      this.enrollment = null;
      this.name = client.name;
      this.error.getEnrollment = "";
      if (output) {
        // add-client and reset-client-password are the only actions that return the password
        this.enrollment = output;
        this.loading.getEnrollment = false;
        this.isShown = true;
        return;
      }
      this.loading.getEnrollment = true;
      this.isShown = true;
      const fail = (message) => {
        this.error.getEnrollment = message;
        this.loading.getEnrollment = false;
      };
      this.runModuleTask({
        action: "get-client-enrollment",
        data: { name: client.name },
        completed: (output) => {
          this.enrollment = output;
          this.loading.getEnrollment = false;
        },
        aborted: fail,
        failed: fail,
      });
    },
    hide() {
      // The scripts hold the machine password: do not keep them in memory
      this.isShown = false;
      this.enrollment = null;
    },
    requestReset() {
      const name = this.name;
      this.hide();
      this.$emit("reset", name);
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";

// Title above the list, not beside it as Carbon does for a short description
.enrollment-warning ::v-deep .bx--inline-notification__subtitle {
  flex-basis: 100%;
}

// Carbon caps notifications, tabs and snippets at different widths: line them up with the details
.enrollment-warning,
.enrollment-info,
.enrollment-tabs ::v-deep .bx--snippet {
  max-width: none;
}

.enrollment-tabs ::v-deep .bx--tabs__nav-item {
  max-width: none;
}

.warning-list {
  list-style: disc;
  padding-left: $spacing-05;

  li + li {
    margin-top: $spacing-02;
  }
}

.enrollment-hidden {
  max-width: none;
  margin-top: $spacing-05;
}

.enrollment-tabs {
  margin-top: $spacing-05;
}

.facts-caption {
  margin-top: $spacing-06;
  margin-bottom: $spacing-03;
  font-size: 0.875rem;
  color: $text-02;
}

.enrollment-facts {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  gap: $spacing-03 $spacing-06;
  padding: $spacing-05;
  border: 1px solid $ui-03;

  dt {
    font-weight: 600;
  }

  dd code {
    overflow-wrap: anywhere;
  }
}

// On a phone the value goes under its label
@media (max-width: 42rem) {
  .enrollment-facts {
    grid-template-columns: minmax(0, 1fr);
    row-gap: $spacing-02;

    dd {
      margin-bottom: $spacing-03;
    }
  }
}
</style>
