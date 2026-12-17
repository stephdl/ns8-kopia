<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ $t("clients.title") }}</h2>
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <ClientEnrollmentModal
          ref="enrollment"
          @reset="(name) => $refs.reset.show({ name })"
        />
        <ClientResetModal
          ref="reset"
          @done="(client, output) => $refs.enrollment.show(client, output)"
        />
        <ClientRemoveModal ref="remove" @removed="listClients" />
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-tile light>
          <div class="toolbar">
            <NsButton
              kind="primary"
              :icon="Add20"
              :disabled="!configured"
              @click="showAddModal"
              >{{ $t("clients.add_machine") }}</NsButton
            >
            <NsButton
              kind="secondary"
              :icon="Restart20"
              :loading="isPageLoading"
              :disabled="isPageLoading || !configured"
              @click="listClients"
              >{{ $t("clients.refresh") }}</NsButton
            >
          </div>
          <!-- NsDataTable has no slot beside its search, so the page owns both filters -->
          <div class="filters">
            <cv-search
              v-model="search"
              :label="$t('clients.search_machines')"
              :placeholder="$t('clients.search_machines')"
              size="large"
              :clear-aria-label="core.$t('common.clear_search')"
              :disabled="!configured"
              class="search-filter"
            />
            <NsComboBox
              v-model="stateFilter"
              :options="stateOptions"
              :title="$t('clients.filter_state')"
              :label="core.$t('common.choose')"
              :disabled="!configured"
              auto-highlight
              class="state-filter"
            />
            <cv-link class="clear-filters" @click="clearFilters">{{
              $t("clients.clear_filters")
            }}</cv-link>
          </div>
          <NsDataTable
            :allRows="filteredClients"
            :columns="i18nTableColumns"
            :rawColumns="tableColumns"
            :sortable="true"
            :pageSizes="[10, 25, 50, 100]"
            :overflow-menu="true"
            :isLoading="loading.getConfiguration || loading.listClients"
            :skeletonRows="3"
            :isErrorShown="!!error.listClients"
            :errorTitle="$t('action.list-clients')"
            :errorDescription="error.listClients"
            :itemsPerPageLabel="core.$t('pagination.items_per_page')"
            :rangeOfTotalItemsLabel="core.$t('pagination.range_of_total_items')"
            :ofTotalPagesLabel="core.$t('pagination.of_total_pages')"
            :backwardText="core.$t('pagination.previous_page')"
            :forwardText="core.$t('pagination.next_page')"
            :pageNumberLabel="core.$t('pagination.page_number')"
            @updatePage="tablePage = $event"
          >
            <template slot="empty-state">
              <NsEmptyState
                v-if="!configured"
                :title="$t('status.not_configured')"
              >
                <template #description>
                  <div class="mg-bottom">
                    {{ $t("clients.not_configured_description") }}
                  </div>
                  <NsButton
                    kind="ghost"
                    :icon="ArrowRight20"
                    @click="goToAppPage(instanceName, 'settings')"
                    >{{ $t("status.configure") }}</NsButton
                  >
                </template>
              </NsEmptyState>
              <NsEmptyState
                v-else-if="clients.length"
                :title="$t('clients.no_matching_machines')"
              >
                <template #description>
                  <NsButton
                    kind="ghost"
                    :icon="Close20"
                    @click="clearFilters"
                    >{{ $t("clients.clear_filters") }}</NsButton
                  >
                </template>
              </NsEmptyState>
              <NsEmptyState v-else :title="$t('clients.no_machines')">
                <template #description>
                  <div class="mg-bottom">
                    {{ $t("clients.no_machines_description") }}
                  </div>
                  <NsButton
                    kind="primary"
                    :icon="Add20"
                    @click="showAddModal"
                    >{{ $t("clients.add_machine") }}</NsButton
                  >
                </template>
              </NsEmptyState>
            </template>
            <template slot="data">
              <cv-data-table-row
                v-for="(row, rowIndex) in tablePage"
                :key="`${rowIndex}`"
                :value="`${rowIndex}`"
              >
                <cv-data-table-cell class="break-word">
                  <cv-link href="#" @click.prevent="goToMachine(row.name)">{{
                    row.name
                  }}</cv-link>
                </cv-data-table-cell>
                <cv-data-table-cell class="break-word">{{
                  row.owner_email || "-"
                }}</cv-data-table-cell>
                <cv-data-table-cell>
                  <template v-if="row.last_backup">
                    <div>{{ formatRelative(row.last_backup) }}</div>
                    <div class="absolute-date">
                      {{ formatDateTime(row.last_backup) }}
                    </div>
                  </template>
                  <template v-else>-</template>
                </cv-data-table-cell>
                <cv-data-table-cell>{{
                  row.total_size | byteFormat
                }}</cv-data-table-cell>
                <cv-data-table-cell>
                  <!-- A green OK next to an errors tag reads as a contradiction -->
                  <NsTag
                    v-if="!(row.state === 'ok' && row.error_count > 0)"
                    :label="$t('clients.state_' + row.state)"
                    :kind="stateKind(row.state)"
                    :class="{ 'tag-late': row.state === 'late' }"
                  />
                  <button
                    v-if="row.error_count > 0"
                    type="button"
                    class="errors-button"
                    :title="
                      $t(
                        row.errors_excluded
                          ? 'clients.errors_excluded_title'
                          : 'clients.folder_show_errors'
                      )
                    "
                    @click="goToMachineErrors(row.name)"
                  >
                    <!-- Gray: the admin excluded every failing path, the next backup clears them -->
                    <NsTag
                      :kind="row.errors_excluded ? 'gray' : 'red'"
                      :label="
                        $tc(
                          row.errors_excluded
                            ? 'clients.errors_count_excluded'
                            : 'clients.errors_count',
                          row.error_count,
                          { count: row.error_count }
                        )
                      "
                    />
                  </button>
                </cv-data-table-cell>
                <cv-data-table-cell>
                  <!-- A desktop backs up nothing until the admin adds its folders: keep the way in sight -->
                  <cv-link href="#" @click.prevent="goToMachine(row.name)">{{
                    row.folder_count == null
                      ? $t("clients.manage_folders")
                      : $tc("clients.folders_count", row.folder_count, {
                          count: row.folder_count,
                        })
                  }}</cv-link>
                </cv-data-table-cell>
                <cv-data-table-cell class="table-overflow-menu-cell">
                  <cv-overflow-menu flip-menu class="table-overflow-menu">
                    <cv-overflow-menu-item
                      @click="goToMachineAddFolder(row.name)"
                    >
                      <NsMenuItem
                        :icon="Add20"
                        :label="$t('machine.add_folder')"
                      />
                    </cv-overflow-menu-item>
                    <cv-overflow-menu-item @click="$refs.enrollment.show(row)">
                      <NsMenuItem
                        :icon="Document20"
                        :label="$t('clients.show_enrollment')"
                      />
                    </cv-overflow-menu-item>
                    <cv-overflow-menu-item @click="$refs.reset.show(row)">
                      <NsMenuItem
                        :icon="Reset20"
                        :label="$t('clients.reset_password')"
                      />
                    </cv-overflow-menu-item>
                    <NsMenuDivider />
                    <cv-overflow-menu-item
                      danger
                      @click="$refs.remove.show(row)"
                    >
                      <NsMenuItem
                        :icon="TrashCan20"
                        :label="$t('clients.remove')"
                      />
                    </cv-overflow-menu-item>
                  </cv-overflow-menu>
                </cv-data-table-cell>
              </cv-data-table-row>
            </template>
          </NsDataTable>
        </cv-tile>
      </cv-column>
    </cv-row>
    <!-- add -->
    <NsModal
      size="default"
      :visible="isShownAddModal"
      :primary-button-disabled="loading.addClient || loading.countSnapshots"
      :isLoading="loading.addClient || loading.countSnapshots"
      @modal-hidden="isShownAddModal = false"
      @primary-click="verifyOrAddClient"
    >
      <template slot="title">{{ $t("clients.add_machine") }}</template>
      <template slot="content">
        <p class="mg-bottom">{{ $t("clients.add_description") }}</p>
        <cv-form @submit.prevent="verifyOrAddClient">
          <NsTextInput
            v-model.trim="newUsername"
            :label="$t('clients.username')"
            :helper-text="$t('clients.username_helper')"
            placeholder="accounting"
            :invalid-message="$t(error.username)"
            :disabled="loading.addClient"
            class="mg-bottom"
            ref="username"
          />
          <NsTextInput
            v-model.trim="newHostname"
            :label="$t('clients.hostname')"
            :helper-text="$t('clients.hostname_helper')"
            placeholder="pc-accounting-01"
            :invalid-message="$t(error.hostname)"
            :disabled="loading.addClient"
            class="mg-bottom"
            ref="hostname"
          />
          <NsTextInput
            v-model.trim="newOwnerEmail"
            type="email"
            :label="$t('clients.owner_email')"
            :helper-text="$t('clients.owner_email_helper')"
            placeholder="anna@example.org"
            :invalid-message="$t(error.owner_email)"
            :disabled="loading.addClient"
            class="mg-bottom"
            ref="owner_email"
          />
          <NsInlineNotification
            v-if="existingSnapshots"
            kind="warning"
            :title="$t('clients.existing_snapshots_title')"
            :description="
              $tc(
                'clients.existing_snapshots_description',
                existingSnapshots.count,
                {
                  count: existingSnapshots.count,
                  first: formatDateTime(existingSnapshots.first),
                  last: formatDateTime(existingSnapshots.last),
                }
              )
            "
            :showCloseButton="false"
          />
          <NsInlineNotification
            v-if="error.countSnapshots"
            kind="error"
            :title="$t('action.count-snapshots')"
            :description="error.countSnapshots"
            :showCloseButton="false"
          />
          <NsInlineNotification
            v-if="error.addClient"
            kind="error"
            :title="$t('action.add-client')"
            :description="error.addClient"
            :showCloseButton="false"
          />
        </cv-form>
      </template>
      <template slot="secondary-button">{{
        core.$t("common.cancel")
      }}</template>
      <template slot="primary-button">{{
        existingSnapshots ? $t("clients.add_keep_snapshots") : $t("clients.add")
      }}</template>
    </NsModal>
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
import ClientFormat, { CLIENT_STATES } from "@/mixins/clientFormat";
import { createSealKey, openSealed } from "@/lib/seal";
import ClientEnrollmentModal from "@/components/ClientEnrollmentModal";
import ClientResetModal from "@/components/ClientResetModal";
import ClientRemoveModal from "@/components/ClientRemoveModal";

// Same rule as the backend
const NAME_PATTERN = /^[a-z0-9]([a-z0-9._-]{0,62}[a-z0-9])?$/;

export default {
  name: "Clients",
  components: {
    ClientEnrollmentModal,
    ClientResetModal,
    ClientRemoveModal,
  },
  mixins: [
    TaskService,
    IconService,
    UtilService,
    QueryParamService,
    PageTitleService,
    ClientFormat,
    ModuleTask,
  ],
  pageTitle() {
    return this.$t("clients.title") + " - " + this.appName;
  },
  data() {
    return {
      q: {
        page: "clients",
        state: "",
      },
      urlCheckInterval: null,
      clients: [],
      search: "",
      clientStates: CLIENT_STATES,
      tablePage: [],
      tableColumns: [
        "name",
        "owner_email",
        "last_backup",
        "total_size",
        "state",
        "folders",
      ],
      // Before the first configuration there is no server to ask
      configured: true,
      isShownAddModal: false,
      newUsername: "",
      newHostname: "",
      newOwnerEmail: "",
      // Name already checked for old snapshots: the next click saves
      verifiedName: "",
      existingSnapshots: null,
      loading: {
        getConfiguration: false,
        listClients: false,
        addClient: false,
        countSnapshots: false,
      },
      error: {
        listClients: "",
        addClient: "",
        countSnapshots: "",
        username: "",
        hostname: "",
        owner_email: "",
      },
    };
  },
  watch: {
    newUsername() {
      this.resetVerification();
    },
    newHostname() {
      this.resetVerification();
    },
  },
  computed: {
    ...mapState(["instanceName", "core", "appName"]),
    // The configuration loads first, then the machines: one state for both, so the two buttons
    // spin together instead of one after the other
    isPageLoading() {
      return this.loading.getConfiguration || this.loading.listClients;
    },
    // A state typed by hand in the URL that does not exist filters nothing
    activeState() {
      return this.clientStates.includes(this.q.state) ? this.q.state : "";
    },
    // The combo box needs a real value for "all", the URL keeps an empty one
    stateFilter: {
      get() {
        return this.activeState || "any";
      },
      set(value) {
        this.q.state = value === "any" ? "" : value || "";
      },
    },
    stateOptions() {
      return ["any", ...this.clientStates].map((state) => ({
        name: state,
        value: state,
        label:
          state === "any"
            ? this.$t("clients.filter_all")
            : this.$t("clients.state_" + state),
      }));
    },
    filteredClients() {
      const search = this.search.trim().toLowerCase();
      return this.clients.filter(
        (c) =>
          (!this.activeState || c.state === this.activeState) &&
          (!search ||
            c.name.toLowerCase().includes(search) ||
            (c.owner_email || "").toLowerCase().includes(search))
      );
    },
    i18nTableColumns() {
      return this.tableColumns.map((column) =>
        this.$t("clients.col_" + column)
      );
    },
  },
  created() {
    // One key pair for the page, ready before any click. Without WebCrypto (page not served
    // over HTTPS) it is null and the actions answer in plain text.
    this.sealKey = createSealKey().catch(() => null);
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
    getConfiguration() {
      this.loading.getConfiguration = true;
      const done = () => {
        this.loading.getConfiguration = false;
      };
      this.runModuleTask({
        action: "get-configuration",
        completed: (config) => {
          this.configured = config.host !== "";
          done();
          if (this.configured) {
            this.listClients();
          }
        },
        aborted: done,
        failed: done,
      });
    },
    listClients() {
      this.loading.listClients = true;
      this.error.listClients = "";
      const fail = (message) => {
        this.error.listClients = message;
        this.loading.listClients = false;
      };
      this.runModuleTask({
        action: "list-clients",
        completed: (output) => {
          this.clients = output.clients;
          this.loading.listClients = false;
        },
        aborted: fail,
        failed: fail,
      });
    },
    clearFilters() {
      this.search = "";
      this.q.state = "";
    },
    showAddModal() {
      this.newUsername = "";
      this.newHostname = "";
      this.newOwnerEmail = "";
      this.resetVerification();
      this.error.addClient = "";
      this.error.username = "";
      this.error.hostname = "";
      this.error.owner_email = "";
      this.isShownAddModal = true;
    },
    validateAddClient() {
      this.error.username = "";
      this.error.hostname = "";
      this.error.owner_email = "";
      let focus = "";
      // Kopia names are case-sensitive: one case avoids PC01 and pc01 being two machines
      this.newUsername = this.newUsername.trim().toLowerCase();
      this.newHostname = this.newHostname.trim().toLowerCase();
      for (const field of ["username", "hostname"]) {
        const value =
          field === "username" ? this.newUsername : this.newHostname;
        if (!value) {
          this.error[field] = "common.required";
        } else if (!NAME_PATTERN.test(value)) {
          this.error[field] = "clients.name_format";
        }
        focus = focus || (this.error[field] ? field : "");
      }
      if (this.newOwnerEmail && !this.isEmail(this.newOwnerEmail)) {
        this.error.owner_email = "clients.owner_email_invalid";
        focus = focus || "owner_email";
      }
      if (focus) {
        this.focusElement(focus);
      }
      return !focus;
    },
    resetVerification() {
      this.verifiedName = "";
      this.existingSnapshots = null;
      this.error.countSnapshots = "";
    },
    verifyOrAddClient() {
      if (!this.validateAddClient()) {
        return;
      }
      const name = `${this.newUsername}@${this.newHostname}`;
      if (this.verifiedName === name) {
        this.addClient();
        return;
      }
      this.loading.countSnapshots = true;
      this.error.countSnapshots = "";
      // The admin may cancel or change the name while the check runs: ignore a stale answer
      const isCurrent = () =>
        this.isShownAddModal &&
        `${this.newUsername}@${this.newHostname}` === name;
      const fail = (message) => {
        this.loading.countSnapshots = false;
        if (isCurrent()) {
          this.error.countSnapshots = message;
        }
      };
      this.runModuleTask({
        action: "count-snapshots",
        data: { name },
        completed: (output) => {
          this.loading.countSnapshots = false;
          if (!isCurrent()) {
            return;
          }
          this.verifiedName = name;
          if (output.count > 0) {
            // The admin reads the warning, then saves on purpose
            this.existingSnapshots = output;
          } else {
            this.addClient();
          }
        },
        validationFailed: (validationErrors) => {
          this.loading.countSnapshots = false;
          if (!isCurrent()) {
            return;
          }
          for (const e of validationErrors) {
            this.error[e.parameter] = "clients." + e.error;
          }
          this.focusElement(validationErrors[0].parameter);
        },
        aborted: fail,
        failed: fail,
      });
    },
    async addClient() {
      this.loading.addClient = true;
      this.error.addClient = "";
      const fail = (message) => {
        this.error.addClient = message;
        this.loading.addClient = false;
      };
      // Read before the await: these are the values the snapshot check verified
      const data = {
        username: this.newUsername,
        hostname: this.newHostname,
        owner_email: this.newOwnerEmail,
      };
      const seal = await this.sealKey;
      if (seal) {
        data.public_key = seal.publicKey;
      }
      this.runModuleTask({
        action: "add-client",
        data,
        title: this.$t("clients.adding_machine"),
        // The output holds the machine password: keep it out of the notification list
        isNotificationHidden: true,
        completed: async (sealed) => {
          // The machine exists whatever happens to its script
          this.listClients();
          let output;
          try {
            output = await openSealed(sealed, seal);
          } catch (e) {
            console.error("cannot read the add-client output", e);
            fail(this.$t("error.generic_error"));
            return;
          }
          this.loading.addClient = false;
          this.isShownAddModal = false;
          this.$refs.enrollment.show({ name: output.name }, output);
        },
        validationFailed: (validationErrors) => {
          const fields = validationErrors.filter(
            (e) => e.parameter in this.error
          );
          if (!fields.length) {
            // public_key has no input to show an error on
            fail(this.$t("error.generic_error"));
            return;
          }
          this.loading.addClient = false;
          for (const e of fields) {
            this.error[e.parameter] = "clients." + e.error;
          }
          this.focusElement(fields[0].parameter);
        },
        aborted: fail,
        failed: fail,
      });
    },
    goToMachine(name) {
      this.goToAppPage(this.instanceName, "machine", { machine: name });
    },
    goToMachineErrors(name) {
      this.goToAppPage(this.instanceName, "machine", {
        machine: name,
        errors: "1",
      });
    },
    goToMachineAddFolder(name) {
      this.goToAppPage(this.instanceName, "machine", {
        machine: name,
        add: "1",
      });
    },
  },
};
</script>

<style scoped lang="scss">
@import "../styles/carbon-utils";

.mg-bottom {
  margin-bottom: $spacing-05;
}

.errors-button {
  padding: 0;
  border: 0;
  background: none;
  cursor: pointer;
}

// Carbon sets a default cursor on the tag itself, which hides the link cue
.errors-button ::v-deep .bx--tag {
  cursor: inherit;
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: $spacing-05;
  margin-bottom: $spacing-05;
}

// Same layout as the core Applications page
.filters {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 1rem 1.5rem;
  margin-bottom: 1.5rem;
}

.search-filter {
  max-width: 16.625rem;
  min-width: 11.25rem;
}

.state-filter {
  width: 16.625rem;
}

.clear-filters {
  flex-shrink: 0;
  margin-bottom: $spacing-03;
}

.break-word {
  word-wrap: break-word;
  overflow-wrap: anywhere;
}

.absolute-date {
  font-size: 0.75rem;
  color: $text-02;
}

.tag-late {
  background-color: #f1c21b;
  color: #161616;
}
</style>
