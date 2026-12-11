<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <NsModal
    size="default"
    :visible="isShown"
    :primary-button-disabled="loading"
    :isLoading="loading"
    @modal-hidden="hide"
    @primary-click="save"
  >
    <template slot="title">{{
      $t("machine.owner_title", { name: name })
    }}</template>
    <template slot="content">
      <cv-form @submit.prevent="save">
        <NsTextInput
          v-model.trim="email"
          type="email"
          :label="$t('machine.owner_label')"
          :helper-text="$t('machine.owner_helper')"
          :invalid-message="fieldError"
          :disabled="loading"
          placeholder="anna@example.org"
          ref="owner_email"
        />
      </cv-form>
      <NsInlineNotification
        v-if="error"
        kind="error"
        :title="$t('action.set-client-owner')"
        :description="error"
        :showCloseButton="false"
      />
    </template>
    <template slot="secondary-button">{{ core.$t("common.cancel") }}</template>
    <template slot="primary-button">{{ $t("machine.owner_save") }}</template>
  </NsModal>
</template>

<script>
import { mapState } from "vuex";
import { TaskService, UtilService } from "@nethserver/ns8-ui-lib";
import ModuleTask from "@/mixins/moduleTask";

export default {
  name: "ClientOwnerModal",
  mixins: [TaskService, UtilService, ModuleTask],
  data() {
    return {
      isShown: false,
      name: "",
      email: "",
      loading: false,
      fieldError: "",
      error: "",
    };
  },
  computed: {
    ...mapState(["instanceName", "core"]),
  },
  watch: {
    email() {
      this.fieldError = "";
    },
  },
  methods: {
    show(name, ownerEmail) {
      this.name = name;
      this.email = ownerEmail || "";
      this.error = "";
      this.fieldError = "";
      this.isShown = true;
    },
    hide() {
      this.isShown = false;
    },
    save() {
      if (this.loading) {
        return;
      }
      if (this.email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(this.email)) {
        this.fieldError = this.$t("machine.owner_invalid");
        this.focusElement("owner_email");
        return;
      }
      this.loading = true;
      this.error = "";
      const fail = (message) => {
        this.error = message;
        this.loading = false;
      };
      this.runModuleTask({
        action: "set-client-owner",
        data: { name: this.name, owner_email: this.email },
        title: this.$t("machine.owner_saving", { name: this.name }),
        completed: () => {
          this.loading = false;
          this.hide();
          this.$emit("saved");
        },
        validationFailed: (errors) => {
          this.loading = false;
          // Any error on the field means a bad address
          if (
            errors.some(
              (e) => e.parameter === "owner_email" || e.field === "owner_email"
            )
          ) {
            this.fieldError = this.$t("machine.owner_invalid");
            this.focusElement("owner_email");
          } else {
            this.error = this.$t("error.generic_error");
          }
        },
        aborted: fail,
        failed: fail,
      });
    },
  },
};
</script>
