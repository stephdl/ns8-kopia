<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("alerts.title") }}</h2>
      </cv-column>
    </cv-row>
    <cv-row v-if="error.getConfiguration">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.get-configuration')"
          :description="error.getConfiguration"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <!-- Nothing here can be saved before the host is set: show the way there, not grey fields -->
    <cv-row v-if="isNotConfigured">
      <cv-column>
        <cv-tile light>
          <NsEmptyState :title="$t('alerts.not_configured_title')">
            <template #description>
              <div class="mg-bottom">
                {{ $t("alerts.not_configured_description") }}
              </div>
              <NsButton
                kind="primary"
                :icon="ArrowRight20"
                @click="goToSettings"
                >{{ $t("alerts.go_to_settings") }}</NsButton
              >
            </template>
          </NsEmptyState>
        </cv-tile>
      </cv-column>
    </cv-row>
    <cv-row v-else>
      <cv-column>
        <cv-tile light>
          <cv-form @submit.prevent="configureModule">
            <NsInlineNotification
              v-if="!smarthostEnabled && !loading.getConfiguration"
              kind="warning"
              :title="$t('alerts.smarthost_missing_title')"
              :description="$t('alerts.smarthost_missing_description')"
              :actionLabel="$t('alerts.go_to_smarthost')"
              @action="goToSmarthost"
              :showCloseButton="false"
              class="maxwidth"
            />
            <!-- Short numbers side by side on wide screens, like the Policies page -->
            <div class="field-grid">
              <NsTextInput
                type="number"
                min="1"
                max="8760"
                v-model.number="ownerAlertHours"
                :label="$t('alerts.owner_alert_hours')"
                :helper-text="
                  hoursHelper('owner_alert_hours_helper', ownerAlertHours)
                "
                :invalid-message="$t(error.owner_alert_hours)"
                :disabled="stillLoading || !isConfigured"
                class="mg-bottom"
                ref="owner_alert_hours"
              />
              <NsTextInput
                type="number"
                min="1"
                max="8760"
                v-model.number="adminAlertHours"
                :label="$t('alerts.admin_alert_hours')"
                :helper-text="
                  hoursHelper('admin_alert_hours_helper', adminAlertHours)
                "
                :invalid-message="$t(error.admin_alert_hours)"
                :disabled="stillLoading || !isConfigured"
                class="mg-bottom"
                ref="admin_alert_hours"
              />
            </div>
            <NsInlineNotification
              v-if="
                !adminRecipients.length &&
                !loading.getConfiguration &&
                !error.getConfiguration
              "
              kind="warning"
              :title="$t('alerts.no_admin_recipients_title')"
              :description="$t('alerts.no_admin_recipients_description')"
              :showCloseButton="false"
              class="maxwidth"
            />
            <cv-text-area
              v-model="adminRecipientsText"
              :label="$t('alerts.admin_recipients')"
              :helper-text="$t('alerts.admin_recipients_helper')"
              :invalid-message="
                $t(error.admin_recipients, { address: invalidRecipient })
              "
              :disabled="stillLoading || !isConfigured"
              placeholder="it@example.org"
              class="mg-bottom maxwidth"
              ref="admin_recipients"
            />
            <NsTextInput
              v-model.trim="alertSender"
              :label="$t('alerts.alert_sender')"
              :placeholder="defaultSender || 'default_sender'"
              :helper-text="$t('alerts.alert_sender_helper')"
              :invalid-message="$t(error.alert_sender)"
              :disabled="stillLoading || !isConfigured"
              class="mg-bottom maxwidth"
              ref="alert_sender"
            />
            <!-- A closed list: a combo box would let the admin clear it to an invalid value -->
            <cv-dropdown
              v-model="alertLanguage"
              :label="$t('alerts.alert_language')"
              :placeholder="$t('alerts.choose_alert_language')"
              :invalid-message="$t(error.alert_language)"
              :disabled="stillLoading || !isConfigured"
              class="mg-bottom maxwidth"
              ref="alert_language"
            >
              <cv-dropdown-item
                v-for="option in languageOptions"
                :key="option.value"
                :value="option.value"
                >{{ option.label }}</cv-dropdown-item
              >
            </cv-dropdown>
            <cv-row v-if="error.configureModule">
              <cv-column>
                <NsInlineNotification
                  kind="error"
                  :title="$t('action.configure-module')"
                  :description="error.configureModule"
                  :showCloseButton="false"
                />
              </cv-column>
            </cv-row>
            <NsButton
              kind="primary"
              :icon="Save20"
              :loading="loading.configureModule"
              :disabled="stillLoading || !isConfigured"
              >{{ $t("alerts.save") }}</NsButton
            >
          </cv-form>
        </cv-tile>
      </cv-column>
    </cv-row>
    <!-- Apart from the form: the action reads the saved settings, not the fields above -->
    <cv-row v-if="!isNotConfigured">
      <cv-column>
        <cv-tile light>
          <h4 class="mg-bottom-sm">{{ $t("alerts.test_mail") }}</h4>
          <p class="test-mail-description maxwidth">
            {{ $t("alerts.test_mail_description") }}
          </p>
          <cv-form @submit.prevent="sendTestMail">
            <div class="test-mail-row">
              <NsTextInput
                v-model.trim="testRecipient"
                type="email"
                :label="$t('alerts.test_mail_recipient')"
                placeholder="it@example.org"
                :invalid-message="$t(error.recipient)"
                :disabled="stillLoading || !smarthostEnabled"
                ref="recipient"
              />
              <NsButton
                type="submit"
                kind="secondary"
                size="field"
                :icon="Email20"
                :loading="loading.sendTestMail"
                :disabled="
                  stillLoading ||
                  !smarthostEnabled ||
                  loading.sendTestMail ||
                  !isEmail(testRecipient)
                "
                class="test-mail-button"
                >{{ $t("alerts.send_test_mail") }}</NsButton
              >
            </div>
            <NsInlineNotification
              v-if="testMailSent"
              kind="success"
              :title="$t('alerts.test_mail_sent')"
              :description="
                $t('alerts.test_mail_sent_description', {
                  recipient: testMailSent,
                })
              "
              :showCloseButton="false"
            />
            <NsInlineNotification
              v-if="error.sendTestMail"
              kind="error"
              :title="$t('action.send-test-mail')"
              :description="error.sendTestMail"
              :showCloseButton="false"
            />
          </cv-form>
        </cv-tile>
      </cv-column>
    </cv-row>
  </cv-grid>
</template>

<script>
import { mapState } from "vuex";
import {
  QueryParamService,
  UtilService,
  TaskService,
  IconService,
  PageTitleService,
} from "@nethserver/ns8-ui-lib";
import ModuleTask from "@/mixins/moduleTask";
import DurationFormat from "@/mixins/durationFormat";

// Language names stay in their own language, like in a language switcher
const LANGUAGES = {
  en: "English",
  fr: "Français",
  it: "Italiano",
  de: "Deutsch",
  es: "Español",
  pt: "Português",
  pt_BR: "Português (Brasil)",
  eu: "Euskara",
};

export default {
  name: "Alerts",
  mixins: [
    TaskService,
    IconService,
    UtilService,
    QueryParamService,
    PageTitleService,
    ModuleTask,
    DurationFormat,
  ],
  pageTitle() {
    return this.$t("alerts.title") + " - " + this.appName;
  },
  data() {
    return {
      q: {
        page: "alerts",
      },
      urlCheckInterval: null,
      firstError: "",
      configuredHost: "",
      smarthostEnabled: true,
      defaultSender: "",
      ownerAlertHours: 48,
      adminAlertHours: 96,
      adminRecipientsText: "",
      alertSender: "",
      alertLanguage: "",
      testRecipient: "",
      invalidRecipient: "",
      testMailSent: "",
      loading: {
        getConfiguration: false,
        configureModule: false,
        sendTestMail: false,
      },
      error: {
        getConfiguration: "",
        configureModule: "",
        sendTestMail: "",
        owner_alert_hours: "",
        admin_alert_hours: "",
        admin_recipients: "",
        alert_sender: "",
        alert_language: "",
        recipient: "",
      },
    };
  },
  watch: {
    testRecipient() {
      this.testMailSent = "";
      this.error.sendTestMail = "";
    },
  },
  computed: {
    ...mapState(["instanceName", "core", "appName"]),
    stillLoading() {
      return this.loading.getConfiguration || this.loading.configureModule;
    },
    isConfigured() {
      return this.configuredHost !== "";
    },
    isNotConfigured() {
      return (
        !this.isConfigured &&
        !this.loading.getConfiguration &&
        !this.error.getConfiguration
      );
    },
    languageOptions() {
      return Object.keys(LANGUAGES).map((code) => ({
        name: code,
        value: code,
        label: LANGUAGES[code],
      }));
    },
    adminRecipients() {
      return [
        ...new Set(
          this.adminRecipientsText.split(/[\s,;]+/).filter((r) => r !== "")
        ),
      ];
    },
  },
  created() {
    this.getConfiguration();
  },
  beforeRouteEnter(to, from, next) {
    next((vm) => {
      vm.watchQueryData(vm);
      vm.urlCheckInterval = vm.initUrlBindingForApp(vm, vm.q.page);
    });
  },
  beforeRouteLeave(to, from, next) {
    clearInterval(this.urlCheckInterval);
    next();
  },
  methods: {
    isEmail(value) {
      return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
    },
    hoursHelper(key, hours) {
      const helper = this.$t("alerts." + key);
      // Below two days the span would only repeat the hours
      if (!this.isHours(hours) || hours < 48) {
        return helper;
      }
      return (
        helper +
        " " +
        this.$t("alerts.hours_span", { span: this.formatHours(hours) })
      );
    },
    isHours(value, max = 8760) {
      return Number.isInteger(value) && value >= 1 && value <= max;
    },
    goToSettings() {
      this.goToAppPage(this.instanceName, "settings");
    },
    goToSmarthost() {
      this.core.$router.push("/settings/smarthost");
    },
    getConfiguration() {
      this.loading.getConfiguration = true;
      this.error.getConfiguration = "";
      this.runModuleTask({
        action: "get-configuration",
        completed: this.getConfigurationCompleted,
        aborted: (message) => {
          this.error.getConfiguration = message;
          this.loading.getConfiguration = false;
        },
        failed: (message) => {
          this.error.getConfiguration = message;
          this.loading.getConfiguration = false;
        },
      });
    },
    getConfigurationCompleted(config) {
      this.configuredHost = config.host;
      this.smarthostEnabled = config.smarthost_enabled;
      this.defaultSender = config.default_sender || "";
      this.ownerAlertHours = config.owner_alert_hours;
      this.adminAlertHours = config.admin_alert_hours;
      this.adminRecipientsText = (config.admin_recipients || []).join("\n");
      this.alertSender = config.alert_sender || "";
      this.alertLanguage = config.alert_language;
      if (!this.testRecipient && this.adminRecipients.length) {
        this.testRecipient = this.adminRecipients[0];
      }
      this.loading.getConfiguration = false;
    },
    fail(field, message) {
      this.error[field] = message;
      if (!this.firstError) {
        this.firstError = field;
      }
    },
    validateConfigureModule() {
      this.clearErrors(this);
      this.firstError = "";
      if (!this.isHours(this.ownerAlertHours)) {
        this.fail("owner_alert_hours", "settings.hours_range");
      }
      if (!this.isHours(this.adminAlertHours)) {
        this.fail("admin_alert_hours", "settings.hours_range");
      } else if (
        this.isHours(this.ownerAlertHours) &&
        this.adminAlertHours <= this.ownerAlertHours
      ) {
        this.fail("admin_alert_hours", "settings.admin_after_owner");
      }
      // Name the bad address: in a list of ten the admin cannot guess which one
      this.invalidRecipient =
        this.adminRecipients.find((r) => !this.isEmail(r)) || "";
      if (this.invalidRecipient) {
        this.fail("admin_recipients", "settings.recipient_invalid");
      }
      if (this.alertSender && !this.isEmail(this.alertSender)) {
        this.fail("alert_sender", "settings.alert_sender_invalid");
      }
      if (this.firstError) {
        this.focusElement(this.firstError);
      }
      return !this.firstError;
    },
    configureModuleValidationFailed(validationErrors) {
      this.loading.configureModule = false;
      let focusAlreadySet = false;
      for (const validationError of validationErrors) {
        const param = validationError.parameter;
        // A key, translated by the template like the client side errors
        this.error[param] = "settings." + validationError.error;
        if (!focusAlreadySet) {
          this.focusElement(param);
          focusAlreadySet = true;
        }
      }
    },
    configureModule() {
      if (!this.isConfigured || !this.validateConfigureModule()) {
        return;
      }
      this.loading.configureModule = true;
      this.error.configureModule = "";
      const data = {
        owner_alert_hours: this.ownerAlertHours,
        admin_alert_hours: this.adminAlertHours,
        admin_recipients: this.adminRecipients,
        alert_sender: this.alertSender,
        alert_language: this.alertLanguage,
      };
      this.runModuleTask({
        action: "configure-module",
        data,
        title: this.$t("alerts.configuring"),
        description: this.$t("alerts.instance_configuration", {
          instance: this.instanceName,
        }),
        isNotificationHidden: false,
        completed: this.configureModuleCompleted,
        validationFailed: this.configureModuleValidationFailed,
        aborted: (message) => {
          this.error.configureModule = message;
          this.loading.configureModule = false;
        },
        failed: (message) => {
          this.error.configureModule = message;
          this.loading.configureModule = false;
        },
      });
    },
    configureModuleCompleted() {
      this.loading.configureModule = false;
      this.getConfiguration();
    },
    sendTestMail() {
      if (this.loading.sendTestMail || !this.isEmail(this.testRecipient)) {
        return;
      }
      this.error.recipient = "";
      this.error.sendTestMail = "";
      this.testMailSent = "";
      this.loading.sendTestMail = true;
      const recipient = this.testRecipient;
      this.runModuleTask({
        action: "send-test-mail",
        data: { recipient },
        completed: () => {
          this.testMailSent = recipient;
          this.loading.sendTestMail = false;
        },
        validationFailed: (validationErrors) => {
          this.loading.sendTestMail = false;
          this.error.sendTestMail = this.$t(
            "settings." + validationErrors[0].error
          );
        },
        aborted: (message) => {
          this.error.sendTestMail = message;
          this.loading.sendTestMail = false;
        },
        failed: (message) => {
          this.error.sendTestMail = message;
          this.loading.sendTestMail = false;
        },
      });
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";

.mg-bottom {
  margin-bottom: $spacing-06;
}

.maxwidth {
  max-width: 38rem;
}

// Two short fields per line on wide screens, every other control takes the same width
.field-grid {
  display: grid;
  grid-template-columns: 1fr;
  column-gap: 1rem;
  max-width: 38rem;
}

@media (min-width: 672px) {
  .field-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

.mg-bottom-sm {
  margin-bottom: $spacing-03;
}

.test-mail-description {
  margin-bottom: $spacing-05;
  color: $text-02;
}

// Same two columns as the fields above
.test-mail-row {
  display: grid;
  grid-template-columns: 1fr;
  column-gap: 1rem;
  row-gap: $spacing-03;
  align-items: start;
  max-width: 38rem;
  margin-bottom: $spacing-05;
}

@media (min-width: 672px) {
  .test-mail-row {
    grid-template-columns: repeat(2, 1fr);
  }
}

// Down by the height of the field label, so the button sits on the input line
.test-mail-button {
  width: 100%;
  max-width: none;
  margin-top: 1.625rem;
}

@media (max-width: 671px) {
  .test-mail-button {
    margin-top: 0;
  }
}
</style>
