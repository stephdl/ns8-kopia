<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("settings.title") }}</h2>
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
    <cv-row v-if="routeMissing && !loading.getConfiguration">
      <cv-column>
        <NsInlineNotification
          kind="warning"
          :title="$t('settings.route_missing_title')"
          :description="$t('settings.route_missing_description')"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-tile light>
          <cv-form @submit.prevent="configureModule">
            <NsInlineNotification
              v-if="!isConfigured && !loading.getConfiguration"
              kind="info"
              :title="$t('settings.host_choose_title')"
              :description="$t('settings.host_choose_description')"
              :showCloseButton="false"
              class="maxwidth"
            />
            <NsTextInput
              :label="$t('settings.host')"
              placeholder="kopia.example.org"
              v-model.trim="host"
              class="mg-bottom maxwidth"
              :helper-text="hostHelperText"
              :invalid-message="$t(error.host)"
              :disabled="stillLoading || isLocked"
              ref="host"
            />
            <NsToggle
              value="letsEncrypt"
              :label="core.$t('apps_lets_encrypt.request_https_certificate')"
              v-model="isLetsEncryptEnabled"
              :disabled="stillLoading"
              class="mg-bottom"
            >
              <template #tooltip>
                <div class="mg-bottom-sm">
                  {{ core.$t("apps_lets_encrypt.lets_encrypt_tips") }}
                </div>
                <div class="mg-bottom-sm">
                  {{ $t("settings.lets_encrypt_admin_only") }}
                </div>
                <div class="mg-bottom-sm">
                  <cv-link @click="goToCertificates">
                    {{ core.$t("apps_lets_encrypt.go_to_tls_certificates") }}
                  </cv-link>
                </div>
              </template>
              <template slot="text-left">{{
                $t("settings.disabled")
              }}</template>
              <template slot="text-right">{{
                $t("settings.enabled")
              }}</template>
            </NsToggle>
            <NsTextInput
              type="number"
              min="1024"
              max="65535"
              v-model.number="clientPort"
              :label="$t('settings.client_port')"
              :helper-text="clientPortHelperText"
              :invalid-message="$t(error.client_port)"
              :disabled="stillLoading || isLocked"
              class="mg-bottom maxwidth"
              ref="client_port"
            />
            <NsTextInput
              value="admin"
              :label="$t('settings.admin_user')"
              :helper-text="$t('settings.admin_user_helper')"
              disabled
              class="mg-bottom maxwidth"
            />
            <NsToggle
              v-if="adminPasswordSet"
              key="changeAdminPassword"
              value="changeAdminPassword"
              :label="$t('settings.change_admin_password')"
              v-model="isChangeAdminPassword"
              :disabled="stillLoading"
              class="mg-bottom"
            >
              <template slot="text-left">{{
                $t("settings.disabled")
              }}</template>
              <template slot="text-right">{{
                $t("settings.enabled")
              }}</template>
            </NsToggle>
            <NsPasswordInput
              v-if="isAdminPasswordActive"
              key="adminPassword"
              :newPasswordLabel="$t('settings.admin_password')"
              :confirmPasswordLabel="$t('settings.admin_password_confirm')"
              v-model="adminPassword"
              @passwordValidation="onAdminPasswordValidation"
              :newPasswordInvalidMessage="$t(error.admin_password)"
              :confirmPasswordInvalidMessage="$t(error.admin_password_confirm)"
              :passwordHideLabel="core.$t('password.hide_password')"
              :passwordShowLabel="core.$t('password.show_password')"
              :lengthLabel="core.$t('password.long_enough')"
              :lowercaseLabel="core.$t('password.lowercase_letter')"
              :uppercaseLabel="core.$t('password.uppercase_letter')"
              :numberLabel="core.$t('password.number')"
              :symbolLabel="core.$t('password.symbol')"
              :equalLabel="core.$t('password.equal')"
              :focus="focusAdminPassword"
              :minLength="12"
              :disabled="stillLoading"
              class="mg-bottom maxwidth"
            />
            <NsToggle
              value="backupRepository"
              :label="$t('settings.backup_repository')"
              v-model="isBackupRepository"
              :disabled="stillLoading"
              class="mg-bottom"
            >
              <template #tooltip>
                <div class="mg-bottom-sm">
                  {{ $t("settings.backup_repository_on") }}
                </div>
                <div>{{ $t("settings.backup_repository_off") }}</div>
              </template>
              <template slot="text-left">{{
                $t("settings.disabled")
              }}</template>
              <template slot="text-right">{{
                $t("settings.enabled")
              }}</template>
            </NsToggle>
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
            <NsInlineNotification
              v-if="missingFields.length && !stillLoading"
              kind="info"
              :title="$t('settings.to_save')"
              :description="missingFields.join(', ')"
              :showCloseButton="false"
              class="mg-bottom maxwidth"
            />
            <NsButton
              kind="primary"
              :icon="Save20"
              :loading="loading.configureModule"
              :disabled="stillLoading || !isFormValid"
              >{{ $t("settings.save") }}</NsButton
            >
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
import { passwordError } from "@/lib/password";

export default {
  name: "Settings",
  mixins: [
    TaskService,
    IconService,
    UtilService,
    QueryParamService,
    PageTitleService,
    ModuleTask,
  ],
  pageTitle() {
    return this.$t("settings.title") + " - " + this.appName;
  },
  data() {
    return {
      q: {
        page: "settings",
      },
      urlCheckInterval: null,
      firstError: "",
      host: "",
      configuredHost: "",
      isLetsEncryptEnabled: false,
      clientPort: 0,
      clientsCount: 0,
      routeMissing: false,
      adminPasswordSet: false,
      adminPassword: "",
      adminPasswordValidation: null,
      focusAdminPassword: { element: "" },
      isChangeAdminPassword: false,
      isBackupRepository: true,
      loading: {
        getConfiguration: false,
        configureModule: false,
      },
      error: {
        getConfiguration: "",
        configureModule: "",
        host: "",
        client_port: "",
        admin_password: "",
        admin_password_confirm: "",
      },
    };
  },
  watch: {
    adminPassword() {
      this.error.admin_password = "";
      this.error.admin_password_confirm = "";
    },
    isChangeAdminPassword() {
      this.adminPassword = "";
      this.error.admin_password = "";
      this.error.admin_password_confirm = "";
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
    // The host and the port are in the URL of every enrolled machine
    isLocked() {
      return this.isConfigured && this.clientsCount > 0;
    },
    hostHelperText() {
      return this.isLocked ? this.$t("settings.host_locked_helper") : "";
    },
    clientPortHelperText() {
      return this.isLocked
        ? this.$t("settings.host_locked_helper")
        : this.$t("settings.client_port_helper");
    },
    isAdminPasswordActive() {
      // Wait for the configuration: before it loads, every module looks unconfigured
      if (this.loading.getConfiguration) {
        return false;
      }
      return !this.adminPasswordSet || this.isChangeAdminPassword;
    },
    missingFields() {
      const missing = [];
      if (!this.host || !this.host.includes(".")) {
        missing.push(this.$t("settings.host"));
      }
      if (!this.isPort(this.clientPort)) {
        missing.push(this.$t("settings.client_port"));
      }
      if (this.isAdminPasswordActive && !this.adminPassword) {
        missing.push(this.$t("settings.admin_password"));
      }
      return missing;
    },
    isFormValid() {
      return this.missingFields.length === 0;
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
    isPort(value) {
      return Number.isInteger(value) && value >= 1024 && value <= 65535;
    },
    onAdminPasswordValidation(validation) {
      this.adminPasswordValidation = validation;
    },
    goToCertificates() {
      this.core.$router.push("/settings/tls-certificates");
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
      this.host = config.host;
      this.configuredHost = config.host;
      this.isLetsEncryptEnabled = config.lets_encrypt;
      this.clientPort = config.client_port;
      this.clientsCount = config.clients_count;
      this.routeMissing = config.route_missing;
      this.adminPasswordSet = config.admin_password_set;
      this.isBackupRepository = config.backup_repository;
      this.loading.getConfiguration = false;
      this.focusElement("host");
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
      if (!this.host || !this.host.includes(".")) {
        this.fail("host", "common.required");
      }
      if (!this.isPort(this.clientPort)) {
        this.fail("client_port", "settings.client_port_range");
      }
      if (this.isAdminPasswordActive) {
        const v = this.adminPasswordValidation;
        const error = passwordError(this.adminPassword);
        if (error) {
          this.error.admin_password = error;
          this.focusAdminPassword = { element: "newPassword" };
          this.firstError = this.firstError || "admin_password";
        } else if (!v || !v.isEqualOk) {
          this.error.admin_password_confirm = "settings.password_mismatch";
          this.focusAdminPassword = { element: "confirmPassword" };
          this.firstError = this.firstError || "admin_password";
        }
      }
      if (this.firstError && !this.firstError.endsWith("password")) {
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
          if (param === "admin_password") {
            this.focusAdminPassword = { element: "newPassword" };
          } else {
            this.focusElement(param);
          }
          focusAlreadySet = true;
        }
      }
    },
    configureModule() {
      if (!this.validateConfigureModule()) {
        return;
      }
      this.loading.configureModule = true;
      this.error.configureModule = "";
      const data = {
        host: this.host,
        lets_encrypt: this.isLetsEncryptEnabled,
        client_port: this.clientPort,
        backup_repository: this.isBackupRepository,
      };
      // Without a new password the backend keeps the current one
      if (this.isAdminPasswordActive) {
        data.admin_password = this.adminPassword;
      }
      this.runModuleTask({
        action: "configure-module",
        data,
        title: this.$t("settings.configuring"),
        description: this.$t("settings.instance_configuration", {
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
      this.adminPassword = "";
      this.isChangeAdminPassword = false;
      this.getConfiguration();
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
</style>
