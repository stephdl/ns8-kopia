<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <div>
    <NsInlineNotification
      v-if="error.remove"
      kind="error"
      :title="$t('action.remove-client')"
      :description="error.remove"
      :showCloseButton="false"
    />
    <NsModal
      size="default"
      kind="danger"
      :visible="isShown"
      :primary-button-disabled="loading.remove"
      :isLoading="loading.remove"
      @modal-hidden="hide"
      @primary-click="remove"
    >
      <template slot="title">{{
        $t("clients.remove_title", {
          name: client ? client.name : "",
        })
      }}</template>
      <template slot="content">
        <p class="mg-bottom">{{ $t("clients.remove_warning") }}</p>
        <cv-checkbox
          v-model="deleteSnapshots"
          value="deleteSnapshots"
          :label="$t('clients.delete_snapshots')"
          :disabled="loading.remove"
          class="mg-bottom"
        />
        <p v-if="deleteSnapshots">
          {{ $t("clients.delete_snapshots_warning") }}
        </p>
        <p v-else>{{ $t("clients.remove_snapshots") }}</p>
      </template>
      <template slot="secondary-button">{{
        core.$t("common.cancel")
      }}</template>
      <template slot="primary-button">{{ $t("clients.remove") }}</template>
    </NsModal>
  </div>
</template>

<script>
import { mapState } from "vuex";
import { TaskService, UtilService } from "@nethserver/ns8-ui-lib";
import ModuleTask from "@/mixins/moduleTask";

export default {
  name: "ClientRemoveModal",
  mixins: [TaskService, UtilService, ModuleTask],
  data() {
    return {
      isShown: false,
      client: null,
      deleteSnapshots: false,
      loading: { remove: false },
      error: { remove: "" },
    };
  },
  computed: {
    ...mapState(["instanceName", "core"]),
  },
  methods: {
    show(client) {
      this.client = client;
      this.deleteSnapshots = false;
      this.error.remove = "";
      this.isShown = true;
    },
    hide() {
      this.isShown = false;
      this.client = null;
    },
    remove() {
      const client = this.client;
      this.loading.remove = true;
      this.error.remove = "";
      const fail = (message) => {
        this.error.remove = message;
        this.loading.remove = false;
        this.hide();
      };
      this.runModuleTask({
        action: "remove-client",
        data: { name: client.name, delete_snapshots: this.deleteSnapshots },
        title: this.$t("clients.removing_machine", { name: client.name }),
        isNotificationHidden: false,
        completed: () => {
          this.loading.remove = false;
          this.hide();
          this.$emit("removed", client);
        },
        aborted: fail,
        failed: fail,
      });
    },
  },
};
</script>
