<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <div>
    <NsInlineNotification
      v-if="error.reset && !isShown"
      kind="error"
      :title="$t('action.reset-client-password')"
      :description="error.reset"
      :showCloseButton="false"
    />
    <NsModal
      size="default"
      kind="danger"
      :visible="isShown"
      :primary-button-disabled="loading.reset"
      :isLoading="loading.reset"
      @modal-hidden="hide"
      @primary-click="reset"
    >
      <template slot="title">{{
        $t("clients.reset_title", {
          name: client ? client.name : "",
        })
      }}</template>
      <template slot="content">
        <p class="mg-bottom">{{ $t("clients.reset_warning") }}</p>
        <NsInlineNotification
          v-if="error.reset"
          kind="error"
          :title="$t('action.reset-client-password')"
          :description="error.reset"
          :showCloseButton="false"
        />
      </template>
      <template slot="secondary-button">{{
        core.$t("common.cancel")
      }}</template>
      <template slot="primary-button">{{
        $t("clients.reset_password")
      }}</template>
    </NsModal>
  </div>
</template>

<script>
import { mapState } from "vuex";
import { TaskService, UtilService } from "@nethserver/ns8-ui-lib";
import ModuleTask from "@/mixins/moduleTask";
import { createSealKey, openSealed } from "@/lib/seal";

export default {
  name: "ClientResetModal",
  mixins: [TaskService, UtilService, ModuleTask],
  data() {
    return {
      isShown: false,
      client: null,
      loading: { reset: false },
      error: { reset: "" },
    };
  },
  computed: {
    ...mapState(["instanceName", "core"]),
  },
  created() {
    // Without WebCrypto (page not served over HTTPS) the key is null and the action answers in plain text
    this.sealKey = createSealKey().catch(() => null);
  },
  methods: {
    show(client) {
      this.client = client;
      this.error.reset = "";
      this.isShown = true;
    },
    hide() {
      this.isShown = false;
      this.client = null;
    },
    async reset() {
      const client = this.client;
      this.loading.reset = true;
      this.error.reset = "";
      const fail = (message) => {
        this.error.reset = message;
        this.loading.reset = false;
      };
      const data = { name: client.name };
      const seal = await this.sealKey;
      if (seal) {
        data.public_key = seal.publicKey;
      }
      this.runModuleTask({
        action: "reset-client-password",
        data,
        title: this.$t("clients.resetting_password", { name: client.name }),
        // The output holds the machine password: keep it out of the notification list
        isNotificationHidden: true,
        completed: async (sealed) => {
          let output;
          try {
            output = await openSealed(sealed, seal);
          } catch (e) {
            console.error("cannot read the reset-client-password output", e);
            fail(this.$t("error.generic_error"));
            return;
          }
          this.loading.reset = false;
          this.hide();
          this.$emit("done", client, output);
        },
        validationFailed: () => fail(this.$t("error.generic_error")),
        aborted: fail,
        failed: fail,
      });
    },
  },
};
</script>
