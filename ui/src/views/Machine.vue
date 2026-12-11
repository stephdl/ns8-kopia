<!--
  Copyright (C) 2026 Nethesis S.r.l.
  SPDX-License-Identifier: GPL-3.0-or-later
-->
<template>
  <cv-grid fullWidth>
    <cv-row>
      <cv-column>
        <cv-breadcrumb :no-trailing-slash="true" class="breadcrumb">
          <cv-breadcrumb-item>
            <cv-link href="#" @click.prevent="goToClients">{{
              $t("clients.title")
            }}</cv-link>
          </cv-breadcrumb-item>
          <cv-breadcrumb-item>
            <span class="mono">{{ name }}</span>
          </cv-breadcrumb-item>
        </cv-breadcrumb>
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column class="page-title">
        <h2>{{ client ? client.name : name }}</h2>
        <p class="page-description">{{ $t("machine.description") }}</p>
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <ClientEnrollmentModal
          ref="enrollment"
          @reset="(machine) => $refs.reset.show({ name: machine })"
        />
        <ClientResetModal
          ref="reset"
          @done="(machine, output) => $refs.enrollment.show(machine, output)"
        />
        <ClientRemoveModal ref="remove" @removed="goToClients" />
      </cv-column>
    </cv-row>
    <cv-row v-if="error.listClients || notFound">
      <cv-column>
        <NsInlineNotification
          kind="error"
          :title="$t('action.list-clients')"
          :description="error.listClients || $t('machine.not_found')"
          :showCloseButton="false"
        />
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <div class="toolbar">
          <NsButton
            kind="tertiary"
            :icon="Information20"
            :disabled="!name"
            @click="$refs.enrollment.show({ name })"
            >{{ $t("clients.show_enrollment") }}</NsButton
          >
          <cv-overflow-menu
            flip-menu
            :label="$t('machine.machine_actions')"
            tip-position="left"
            class="toolbar-menu"
          >
            <cv-overflow-menu-item @click="$refs.reset.show({ name })">
              <NsMenuItem
                :icon="Reset20"
                :label="$t('clients.reset_password')"
              />
            </cv-overflow-menu-item>
            <NsMenuDivider />
            <cv-overflow-menu-item danger @click="$refs.remove.show({ name })">
              <NsMenuItem
                :icon="TrashCan20"
                :label="$t('machine.remove_machine')"
              />
            </cv-overflow-menu-item>
          </cv-overflow-menu>
        </div>
      </cv-column>
    </cv-row>
    <cv-row class="tiles">
      <cv-column :sm="4" :md="4" :lg="4">
        <cv-tile light class="summary-tile">
          <div class="summary-label">{{ $t("clients.col_state") }}</div>
          <cv-skeleton-text v-if="loading.listClients" />
          <NsTag
            v-else-if="client"
            :label="$t('clients.state_' + client.state)"
            :kind="stateKind(client.state)"
            :icon="stateIcon(client.state)"
            :class="{ 'tag-late': client.state === 'late' }"
          />
          <span v-else>-</span>
        </cv-tile>
      </cv-column>
      <cv-column :sm="4" :md="4" :lg="4">
        <cv-tile light class="summary-tile">
          <div class="summary-label">{{ $t("clients.col_last_backup") }}</div>
          <cv-skeleton-text v-if="loading.listClients" />
          <template v-else-if="client && client.last_backup">
            <div class="summary-value">
              {{ formatRelative(client.last_backup) }}
            </div>
            <div class="absolute-date">
              {{ formatDateTime(client.last_backup) }}
            </div>
          </template>
          <span v-else>-</span>
        </cv-tile>
      </cv-column>
      <cv-column :sm="4" :md="4" :lg="4">
        <cv-tile light class="summary-tile">
          <div class="summary-label">{{ $t("clients.col_total_size") }}</div>
          <cv-skeleton-text v-if="loading.listClients" />
          <div v-else class="summary-value">
            {{ client ? client.total_size : null | byteFormat }}
          </div>
        </cv-tile>
      </cv-column>
      <cv-column :sm="4" :md="4" :lg="4">
        <cv-tile light class="summary-tile">
          <div class="summary-label">{{ $t("clients.col_owner_email") }}</div>
          <cv-skeleton-text v-if="loading.listClients" />
          <div v-else class="summary-value break-word">
            {{ (client && client.owner_email) || "-" }}
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-tile light>
          <h4 class="tile-title">{{ $t("machine.folders_title") }}</h4>
          <NsInlineNotification
            v-if="error.folderAction"
            kind="error"
            :title="$t('action.' + error.folderAction.action)"
            :description="error.folderAction.message"
            :showCloseButton="false"
          />
          <NsDataTable
            :allRows="folderRows"
            :columns="i18nFolderColumns"
            :rawColumns="folderColumns"
            :sortable="true"
            :overflow-menu="true"
            :isLoading="loading.listFolders && !folders.length"
            :skeletonRows="3"
            :isErrorShown="!!error.listFolders"
            :errorTitle="$t('action.list-client-folders')"
            :errorDescription="error.listFolders"
            v-bind="tableLabels"
            @updatePage="foldersPage = $event"
          >
            <template slot="empty-state">
              <NsEmptyState :title="$t('machine.no_folders')">
                <template #description>
                  <div>{{ $t("machine.no_folders_description") }}</div>
                </template>
              </NsEmptyState>
            </template>
            <template slot="data">
              <cv-data-table-row
                v-for="row in foldersPage"
                :key="row.path"
                :value="row.path"
              >
                <cv-data-table-cell class="break-word mono">{{
                  row.path
                }}</cv-data-table-cell>
                <cv-data-table-cell>
                  <template v-if="row.last_backup">
                    <div>{{ formatRelative(row.last_backup) }}</div>
                    <div class="absolute-date">
                      {{ formatDateTime(row.last_backup) }}
                    </div>
                  </template>
                  <template v-else>{{ $t("clients.folder_never") }}</template>
                </cv-data-table-cell>
                <cv-data-table-cell>{{
                  row.size | byteFormat
                }}</cv-data-table-cell>
                <cv-data-table-cell>
                  <cv-inline-loading
                    v-if="busyFolder === row.path"
                    state="loading"
                    :loading-text="
                      row.disabled
                        ? $t('clients.folder_enable')
                        : $t('clients.folder_disable')
                    "
                  />
                  <template v-else>
                    <NsTag
                      v-if="row.disabled"
                      kind="gray"
                      :label="$t('clients.folder_disabled')"
                    />
                    <NsTag
                      v-else-if="row.error_count == 0"
                      kind="green"
                      :label="$t('clients.state_ok')"
                      :icon="CheckmarkFilled16"
                    />
                    <button
                      v-if="row.error_count > 0"
                      type="button"
                      class="errors-button"
                      :title="$t('clients.folder_show_errors')"
                      @click="folderErrors = row"
                    >
                      <!-- Gray: a disabled folder does not count for the machine state nor the mails -->
                      <NsTag
                        :kind="row.disabled ? 'gray' : 'red'"
                        :label="
                          $tc('clients.errors_count', row.error_count, {
                            count: row.error_count,
                          })
                        "
                      />
                    </button>
                  </template>
                </cv-data-table-cell>
                <cv-data-table-cell>
                  <cv-link href="#" @click.prevent="startExclusion(row.path)">{{
                    $tc("machine.exclusions_count", row.exclusions, {
                      count: row.exclusions,
                    })
                  }}</cv-link>
                </cv-data-table-cell>
                <cv-data-table-cell class="table-overflow-menu-cell">
                  <cv-overflow-menu
                    flip-menu
                    class="table-overflow-menu"
                    :label="$t('clients.folder_actions')"
                    tip-position="left"
                  >
                    <cv-overflow-menu-item @click="openFolderPolicy(row.path)">
                      <NsMenuItem
                        :icon="Launch20"
                        :label="$t('clients.folder_open')"
                      />
                    </cv-overflow-menu-item>
                    <cv-overflow-menu-item
                      v-if="row.disabled"
                      :disabled="!!busyFolder"
                      @click="setFolderEnabled(row, true)"
                    >
                      <NsMenuItem
                        :icon="Play20"
                        :label="$t('clients.folder_enable')"
                      />
                    </cv-overflow-menu-item>
                    <cv-overflow-menu-item
                      v-else
                      :disabled="!!busyFolder"
                      @click="setFolderEnabled(row, false)"
                    >
                      <NsMenuItem
                        :icon="Pause20"
                        :label="$t('clients.folder_disable')"
                      />
                    </cv-overflow-menu-item>
                    <cv-overflow-menu-item
                      v-if="row.error_count > 0"
                      @click="folderErrors = row"
                    >
                      <NsMenuItem
                        :icon="WarningAlt20"
                        :label="$t('clients.folder_show_errors')"
                      />
                    </cv-overflow-menu-item>
                    <NsMenuDivider />
                    <cv-overflow-menu-item
                      danger
                      :disabled="!!busyFolder"
                      @click="askRemoveFolder(row)"
                    >
                      <NsMenuItem
                        :icon="TrashCan20"
                        :label="$t('clients.folder_remove')"
                      />
                    </cv-overflow-menu-item>
                  </cv-overflow-menu>
                </cv-data-table-cell>
              </cv-data-table-row>
            </template>
          </NsDataTable>
          <cv-form @submit.prevent="addFolder" class="add-folder">
            <cv-text-input
              v-model.trim="newFolder"
              :label="$t('clients.add_folder')"
              :placeholder="$t('clients.folder_placeholder')"
              :helper-text="$t('clients.folder_helper')"
              :invalid-message="error.newFolder ? $t(error.newFolder) : ''"
              :disabled="loading.addFolder"
              ref="newFolder"
              class="add-folder-input mono-input"
            />
            <NsButton
              kind="tertiary"
              size="field"
              :icon="Add20"
              type="submit"
              :loading="loading.addFolder"
              :disabled="loading.addFolder || !newFolder"
              class="add-folder-button"
              >{{ $t("machine.add_folder") }}</NsButton
            >
          </cv-form>
        </cv-tile>
      </cv-column>
    </cv-row>
    <cv-row>
      <cv-column>
        <cv-tile light id="exclusions">
          <h4 class="tile-title">{{ $t("machine.exclusions_title") }}</h4>
          <p class="mg-bottom">{{ $t("machine.exclusions_description") }}</p>
          <cv-form @submit.prevent="addExclude" class="add-exclude">
            <NsTextInput
              v-model.trim="newExclude"
              :label="$t('machine.exclude_field')"
              :helper-text="excludeHelper"
              :invalid-message="excludeInvalidMessage"
              :disabled="loading.setExcludes"
              :placeholder="excludePlaceholder"
              ref="newExclude"
              @focusin.native="onExcludeFocus"
              class="add-exclude-input mono-input"
            />
            <NsButton
              kind="primary"
              size="field"
              :icon="Add20"
              type="submit"
              :loading="loading.setExcludes"
              :disabled="!canAddExclude"
              class="add-exclude-button"
              >{{ $t("machine.add_exclusion") }}</NsButton
            >
          </cv-form>
          <NsInlineNotification
            v-if="error.setExcludes"
            kind="error"
            :title="$t('action.set-client-excludes')"
            :description="error.setExcludes"
            :showCloseButton="false"
          />
          <NsDataTable
            v-if="excludeRows.length"
            :allRows="excludeRows"
            :columns="i18nExcludeColumns"
            :rawColumns="excludeColumns"
            :sortable="true"
            :overflow-menu="true"
            :isLoading="false"
            v-bind="tableLabels"
            @updatePage="excludesPage = $event"
          >
            <template slot="data">
              <cv-data-table-row
                v-for="row in excludesPage"
                :key="row.id"
                :value="row.id"
              >
                <cv-data-table-cell class="break-word mono">{{
                  row.label
                }}</cv-data-table-cell>
                <cv-data-table-cell class="break-word">
                  <span v-if="row.folder" class="mono">{{ row.folder }}</span>
                  <template v-else>{{ $t("machine.every_folder") }}</template>
                </cv-data-table-cell>
                <cv-data-table-cell class="break-word">
                  <code>{{ row.rule }}</code>
                </cv-data-table-cell>
                <cv-data-table-cell class="table-overflow-menu-cell">
                  <NsButton
                    kind="danger--ghost"
                    size="small"
                    :icon="TrashCan20"
                    :disabled="loading.setExcludes"
                    :aria-label="$t('machine.delete_exclusion')"
                    :title="$t('machine.delete_exclusion')"
                    class="bx--btn--icon-only"
                    @click="removeExclude(row)"
                  />
                </cv-data-table-cell>
              </cv-data-table-row>
            </template>
          </NsDataTable>
          <p v-else-if="!loading.listFolders" class="no-excludes">
            {{ $t("machine.no_exclusions") }}
          </p>
          <button
            type="button"
            class="builtin-toggle"
            :aria-expanded="isShownBuiltin ? 'true' : 'false'"
            aria-controls="builtin-excludes"
            @click="isShownBuiltin = !isShownBuiltin"
          >
            <component
              :is="isShownBuiltin ? 'ChevronUp16' : 'ChevronDown16'"
              class="builtin-chevron"
            />
            {{
              $t("machine.builtin_summary", {
                builtin: defaultExcludes.length,
                global: globalExcludes.length,
              })
            }}
          </button>
          <div v-show="isShownBuiltin" id="builtin-excludes">
            <div class="builtin-block">
              <div class="summary-label">
                {{ $t("machine.builtin_patterns") }}
              </div>
              <ul class="builtin-list">
                <li v-for="pattern in defaultExcludes" :key="pattern">
                  <NsTag kind="gray" :label="pattern" class="mono" />
                </li>
              </ul>
            </div>
            <div class="builtin-block">
              <div class="summary-label">
                {{ $t("machine.global_patterns") }}
              </div>
              <ul v-if="globalExcludes.length" class="builtin-list">
                <li v-for="pattern in globalExcludes" :key="pattern">
                  <NsTag kind="gray" :label="pattern" class="mono" />
                </li>
              </ul>
              <p v-else>{{ $t("machine.no_global_patterns") }}</p>
            </div>
            <cv-link href="#" @click.prevent="goToPolicies">{{
              $t("machine.edit_in_policies")
            }}</cv-link>
          </div>
        </cv-tile>
      </cv-column>
    </cv-row>
    <!-- folder errors -->
    <NsModal
      size="large"
      :visible="!!folderErrors"
      @modal-hidden="folderErrors = null"
    >
      <template slot="title">{{
        $t("clients.folder_errors_title", {
          path: folderErrors ? folderErrors.path : "",
        })
      }}</template>
      <template slot="content">
        <div v-if="folderErrors">
          <p class="mg-bottom-sm">
            {{ $t("clients.folder_errors_description") }}
          </p>
          <p
            v-if="
              folderErrors.errors.length <
              folderErrors.error_count + folderErrors.ignored_count
            "
            class="mg-bottom-sm"
          >
            {{
              $t("clients.folder_errors_partial", {
                shown: folderErrors.errors.length,
                count: folderErrors.error_count + folderErrors.ignored_count,
              })
            }}
          </p>
          <!-- Kopia mixes the errors a policy ignores into the same list, with nothing to tell them apart -->
          <p v-if="folderErrors.ignored_count > 0" class="mg-bottom-sm">
            {{
              $tc("clients.folder_errors_ignored", folderErrors.ignored_count, {
                count: folderErrors.ignored_count,
              })
            }}
          </p>
          <NsDataTable
            :allRows="folderErrors.errors"
            :columns="[
              $t('clients.col_error_path'),
              $t('clients.col_error_reason'),
            ]"
            :rawColumns="['path', 'error']"
            :sortable="true"
            isSearchable
            :searchPlaceholder="$t('clients.search_errors')"
            :searchClearLabel="core.$t('common.clear_search')"
            :noSearchResultsLabel="core.$t('common.no_search_results')"
            :noSearchResultsDescription="
              core.$t('common.no_search_results_description')
            "
            :isLoading="false"
            v-bind="tableLabels"
            @updatePage="errorsPage = $event"
          >
            <template slot="data">
              <cv-data-table-row
                v-for="(row, rowIndex) in errorsPage"
                :key="`${rowIndex}`"
                :value="`${rowIndex}`"
              >
                <cv-data-table-cell class="break-word mono">{{
                  row.path || "/"
                }}</cv-data-table-cell>
                <cv-data-table-cell class="break-word">{{
                  row.error
                }}</cv-data-table-cell>
              </cv-data-table-row>
            </template>
          </NsDataTable>
        </div>
      </template>
      <template slot="secondary-button">{{ core.$t("common.close") }}</template>
    </NsModal>
    <!-- remove folder -->
    <NsModal
      size="default"
      kind="danger"
      :visible="!!folderToRemove"
      :primary-button-disabled="loading.removeFolder"
      :isLoading="loading.removeFolder"
      @modal-hidden="cancelRemoveFolder"
      @primary-click="removeFolder"
    >
      <template slot="title">{{
        $t("clients.folder_remove_title", { path: folderToRemove })
      }}</template>
      <template slot="content">
        <p class="mg-bottom">{{ $t("clients.folder_remove_description") }}</p>
        <NsInlineNotification
          v-if="error.removeFolder"
          kind="error"
          :title="$t('action.remove-client-folder')"
          :description="error.removeFolder"
          :showCloseButton="false"
        />
      </template>
      <template slot="secondary-button">{{
        core.$t("common.cancel")
      }}</template>
      <template slot="primary-button">{{
        $t("clients.folder_remove")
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
import ClientFormat from "@/mixins/clientFormat";
import ClientEnrollmentModal from "@/components/ClientEnrollmentModal";
import ClientResetModal from "@/components/ClientResetModal";
import ClientRemoveModal from "@/components/ClientRemoveModal";
import Play20 from "@carbon/icons-vue/es/play/20";
import Pause20 from "@carbon/icons-vue/es/pause/20";
import WarningAlt20 from "@carbon/icons-vue/es/warning--alt/20";
import ChevronDown16 from "@carbon/icons-vue/es/chevron--down/16";
import ChevronUp16 from "@carbon/icons-vue/es/chevron--up/16";
import CheckmarkFilled16 from "@carbon/icons-vue/es/checkmark--filled/16";
import ErrorFilled16 from "@carbon/icons-vue/es/error--filled/16";
import WarningFilled16 from "@carbon/icons-vue/es/warning--filled/16";
import Help16 from "@carbon/icons-vue/es/help/16";

// Kopia compares paths as text: a Windows path keeps its backslashes and drive letter
const FOLDER_PATTERNS = [/^\/./, /^[A-Za-z]:\\/, /^\\\\[^\\]+\\[^\\]+/];

const WINDOWS_ABSOLUTE = [/^[A-Za-z]:\\/, /^\\\\/];

// Same comparison as folder_key() in the backend
function folderKey(path) {
  if (WINDOWS_ABSOLUTE.some((p) => p.test(path))) {
    return (path.length > 3 ? path.replace(/\\+$/, "") : path).toLowerCase();
  }
  return path.replace(/\/+$/, "") || "/";
}

// The folder with its own separator at the end, ready to type the rest of a path
function folderPrefix(path) {
  const sep = path.startsWith("/") ? "/" : "\\";
  return path.replace(new RegExp("\\" + sep + "+$"), "") + sep;
}

export default {
  name: "Machine",
  components: {
    ClientEnrollmentModal,
    ClientResetModal,
    ClientRemoveModal,
    ChevronDown16,
    ChevronUp16,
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
    return this.name + " - " + this.appName;
  },
  data() {
    return {
      // Not in the icon service of ns8-ui-lib
      Play20,
      Pause20,
      WarningAlt20,
      CheckmarkFilled16,
      q: {
        page: "machine",
        machine: "",
      },
      urlCheckInterval: null,
      name: "",
      client: null,
      notFound: false,
      host: "",
      folders: [],
      machineExcludes: [],
      defaultExcludes: [],
      globalExcludes: [],
      foldersPage: [],
      excludesPage: [],
      errorsPage: [],
      folderColumns: ["path", "last_backup", "size", "state", "exclusions"],
      excludeColumns: ["label", "folder", "rule"],
      folderErrors: null,
      folderToRemove: "",
      busyFolder: "",
      newFolder: "",
      newExclude: "",
      isShownBuiltin: false,
      loading: {
        listClients: false,
        listFolders: false,
        addFolder: false,
        removeFolder: false,
        setExcludes: false,
      },
      error: {
        listClients: "",
        listFolders: "",
        folderAction: null,
        removeFolder: "",
        newFolder: "",
        newExclude: "",
        setExcludes: "",
      },
    };
  },
  computed: {
    ...mapState(["instanceName", "core", "appName"]),
    tableLabels() {
      return {
        itemsPerPageLabel: this.core.$t("pagination.items_per_page"),
        rangeOfTotalItemsLabel: this.core.$t("pagination.range_of_total_items"),
        ofTotalPagesLabel: this.core.$t("pagination.of_total_pages"),
        backwardText: this.core.$t("pagination.previous_page"),
        forwardText: this.core.$t("pagination.next_page"),
        pageNumberLabel: this.core.$t("pagination.page_number"),
      };
    },
    i18nFolderColumns() {
      return this.folderColumns.map((c) => this.$t("machine.col_" + c));
    },
    i18nExcludeColumns() {
      return this.excludeColumns.map((c) => this.$t("machine.col_" + c));
    },
    folderRows() {
      return this.folders.map((folder) => ({
        ...folder,
        state: folder.disabled
          ? "disabled"
          : folder.error_count > 0
          ? "errors"
          : "ok",
        exclusions: this.machineExcludes.length + folder.excludes.length,
      }));
    },
    excludeRows() {
      const rows = this.machineExcludes.map((rule) => ({
        id: "*:" + rule,
        label: rule,
        folder: "",
        rule,
      }));
      for (const folder of this.folders) {
        for (const exclude of folder.excludes) {
          rows.push({
            id: folder.path + ":" + exclude.label,
            label: exclude.label,
            folder: folder.path,
            rule: exclude.rule,
          });
        }
      }
      return rows;
    },
    // What the typed value means for this machine, computed as the backend does
    excludeCheck() {
      const value = this.newExclude;
      // A folder and its separator is only the start of a path: nothing to judge yet
      if (!value || this.folders.some((f) => folderPrefix(f.path) === value)) {
        return { kind: "empty" };
      }
      const isWindows = WINDOWS_ABSOLUTE.some((p) => p.test(value));
      if (!value.startsWith("/") && !isWindows) {
        if (this.machineExcludes.includes(value)) {
          return { kind: "error", key: "exclude_exists" };
        }
        return { kind: "pattern" };
      }
      const sep = isWindows ? "\\" : "/";
      const path = value.replace(new RegExp("\\" + sep + "+$"), "") || sep;
      const key = folderKey(path);
      const paths = this.folders.map((f) => f.path);
      if (paths.some((f) => folderKey(f) === key)) {
        return { kind: "error", key: "path_is_folder" };
      }
      const owners = paths.filter((f) => {
        const prefix = folderKey(f);
        return key.startsWith(prefix.endsWith(sep) ? prefix : prefix + sep);
      });
      if (!owners.length) {
        return { kind: "error", key: "path_outside_folders" };
      }
      const folder = owners.reduce((a, b) => (b.length > a.length ? b : a));
      const rest = path
        .slice(folder.replace(new RegExp("\\" + sep + "+$"), "").length)
        .replace(new RegExp("^\\" + sep + "+"), "");
      const rule = "/" + rest.replace(/\\/g, "/");
      const known = this.folders.find((f) => f.path === folder).excludes;
      if (known.some((e) => e.rule === rule)) {
        return { kind: "error", key: "exclude_exists" };
      }
      return { kind: "path", folder, rule };
    },
    excludePlaceholder() {
      return this.folders.length
        ? folderPrefix(this.folders[0].path) + "Videos"
        : "*.iso";
    },
    excludeHelper() {
      const check = this.excludeCheck;
      if (check.kind === "pattern") {
        const key = /[*?[]/.test(this.newExclude)
          ? "machine.hint_pattern_wildcard"
          : "machine.hint_pattern";
        return this.$t(key, { pattern: this.newExclude });
      }
      if (check.kind === "path") {
        return this.$t("machine.hint_path", { path: this.newExclude });
      }
      return check.kind === "empty" ? this.$t("machine.hint_empty") : "";
    },
    excludeInvalidMessage() {
      if (this.error.newExclude) {
        return this.error.newExclude;
      }
      return this.excludeCheck.kind === "error"
        ? this.$t("machine." + this.excludeCheck.key)
        : "";
    },
    canAddExclude() {
      return (
        !this.loading.setExcludes &&
        !this.loading.listFolders &&
        ["pattern", "path"].includes(this.excludeCheck.kind)
      );
    },
  },
  watch: {
    "q.machine"(machine) {
      if (machine && machine !== this.name) {
        this.loadMachine(machine);
      }
    },
    newExclude() {
      this.error.newExclude = "";
    },
  },
  created() {
    this.name = this.getQueryParamsForApp().machine || "";
    this.q.machine = this.name;
    this.getConfiguration();
    this.listClient();
    this.listFolders();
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
    // The page stays mounted when the URL points to another machine: start from scratch
    loadMachine(name) {
      this.name = name;
      this.client = null;
      this.folders = [];
      this.machineExcludes = [];
      this.folderErrors = null;
      this.folderToRemove = "";
      this.busyFolder = "";
      this.newFolder = "";
      this.newExclude = "";
      this.error.newFolder = "";
      this.error.newExclude = "";
      this.error.setExcludes = "";
      this.error.folderAction = null;
      this.listClient();
      this.listFolders();
    },
    stateIcon(state) {
      if (state === "ok") return CheckmarkFilled16;
      if (state === "late_admin") return ErrorFilled16;
      if (state === "late") return WarningFilled16;
      return Help16;
    },
    goToClients() {
      this.goToAppPage(this.instanceName, "clients");
    },
    goToPolicies() {
      this.goToAppPage(this.instanceName, "policies");
    },
    // Put the cursor at the end of the field so the admin types the end of the path
    focusExclude() {
      this.$nextTick(() => {
        const input = this.$refs.newExclude.$el.querySelector("input");
        if (input) {
          input.focus();
          input.setSelectionRange(input.value.length, input.value.length);
        }
      });
    },
    onExcludeFocus() {
      if (!this.newExclude && this.folders.length === 1) {
        this.newExclude = folderPrefix(this.folders[0].path);
        this.focusExclude();
      }
    },
    startExclusion(path) {
      this.newExclude = folderPrefix(path);
      const tile = document.getElementById("exclusions");
      if (tile) {
        tile.scrollIntoView({ behavior: "smooth", block: "start" });
      }
      this.focusExclude();
    },
    getConfiguration() {
      const done = () => {};
      this.runModuleTask({
        action: "get-configuration",
        completed: (config) => {
          this.host = config.host;
          this.defaultExcludes = config.default_excludes || [];
          this.globalExcludes = config.excludes || [];
        },
        aborted: done,
        failed: done,
      });
    },
    listClient() {
      this.loading.listClients = true;
      this.error.listClients = "";
      this.notFound = false;
      const fail = (message) => {
        this.error.listClients = message;
        this.loading.listClients = false;
      };
      this.runModuleTask({
        action: "list-clients",
        completed: (output) => {
          this.client = output.clients.find((c) => c.name === this.name);
          this.notFound = !this.client;
          this.loading.listClients = false;
        },
        aborted: fail,
        failed: fail,
      });
    },
    listFolders() {
      this.loading.listFolders = true;
      this.error.listFolders = "";
      const fail = (message) => {
        this.error.listFolders = message;
        this.loading.listFolders = false;
      };
      this.runModuleTask({
        action: "list-client-folders",
        data: { name: this.name },
        completed: (output) => {
          this.folders = output.folders.map((f) => ({
            ...f,
            excludes: f.excludes || [],
          }));
          this.machineExcludes = output.excludes || [];
          this.loading.listFolders = false;
        },
        aborted: fail,
        failed: fail,
      });
    },
    // Disable keeps the snapshots and is undone with Enable: no confirmation needed
    setFolderEnabled(folder, enabled) {
      const action = enabled ? "enable-client-folder" : "disable-client-folder";
      this.busyFolder = folder.path;
      this.error.folderAction = null;
      const done = (message) => {
        this.busyFolder = "";
        if (message) {
          this.error.folderAction = { action, message };
        }
        this.listFolders();
      };
      this.runModuleTask({
        action,
        data: { name: this.name, path: folder.path },
        title: this.$t(
          enabled ? "clients.enabling_folder" : "clients.disabling_folder",
          { path: folder.path }
        ),
        completed: () => done(""),
        validationFailed: () => done(this.$t("clients.folder_not_found")),
        aborted: done,
        failed: done,
      });
    },
    askRemoveFolder(folder) {
      this.error.removeFolder = "";
      this.folderToRemove = folder.path;
    },
    cancelRemoveFolder() {
      this.folderToRemove = "";
      this.error.removeFolder = "";
    },
    removeFolder() {
      this.loading.removeFolder = true;
      this.error.removeFolder = "";
      const fail = (message) => {
        this.loading.removeFolder = false;
        this.error.removeFolder = message;
      };
      this.runModuleTask({
        action: "remove-client-folder",
        data: { name: this.name, path: this.folderToRemove },
        title: this.$t("clients.removing_folder", {
          path: this.folderToRemove,
        }),
        completed: () => {
          this.loading.removeFolder = false;
          this.folderToRemove = "";
          this.listFolders();
        },
        validationFailed: () => fail(this.$t("clients.folder_not_found")),
        aborted: fail,
        failed: fail,
      });
    },
    // The Policies form of the Kopia web UI rejects user@host:/path (kopia/kopia#5815),
    // its editor accepts the target in the URL. folder-policy.html sends the new tab there.
    openFolderPolicy(path) {
      const [userName, host] = this.name.split("@");
      const page = new URL("folder-policy.html", window.location.href);
      page.hash = "";
      page.search = new URLSearchParams({ userName, host, path });
      try {
        localStorage.setItem(`kopia-host:${page.pathname}`, this.host);
      } catch (e) {
        // Without storage the page asks to open the link from here
      }
      window.open(page, "_blank", "noopener");
    },
    addFolder() {
      this.error.newFolder = "";
      if (!FOLDER_PATTERNS.some((p) => p.test(this.newFolder))) {
        this.error.newFolder = "clients.folder_invalid";
        this.focusElement("newFolder");
        return;
      }
      const path = this.newFolder;
      this.loading.addFolder = true;
      this.error.folderAction = null;
      const fail = (message) => {
        this.loading.addFolder = false;
        this.error.folderAction = { action: "add-client-folder", message };
      };
      this.runModuleTask({
        action: "add-client-folder",
        data: { name: this.name, path },
        title: this.$t("clients.adding_folder", { path }),
        completed: () => {
          this.loading.addFolder = false;
          this.newFolder = "";
          this.listFolders();
        },
        validationFailed: (errors) => {
          this.loading.addFolder = false;
          // Only folder_exists has a string: schema errors mean the path is not valid
          this.error.newFolder =
            errors[0].error === "folder_exists"
              ? "clients.folder_exists"
              : "clients.folder_invalid";
          this.focusElement("newFolder");
        },
        aborted: fail,
        failed: fail,
      });
    },
    addExclude() {
      if (!this.canAddExclude) {
        return;
      }
      const label = this.newExclude;
      if (this.excludeCheck.kind === "pattern") {
        this.saveExcludes(this.machineExcludes.concat(label), null, true);
      } else {
        this.saveExcludes(
          null,
          { folder: this.excludeCheck.folder, label },
          true
        );
      }
    },
    removeExclude(row) {
      if (row.folder) {
        this.saveExcludes(null, { folder: row.folder, drop: row.label }, false);
      } else {
        this.saveExcludes(
          this.machineExcludes.filter((rule) => rule !== row.label),
          null,
          false
        );
      }
    },
    // The server gets the whole lists and answers for them: nothing is patched locally
    saveExcludes(excludes, change, fromField) {
      const folderExcludes = {};
      for (const folder of this.folders) {
        const labels = folder.excludes.map((e) => e.label);
        if (change && change.folder === folder.path) {
          if (change.label) labels.push(change.label);
          if (change.drop) labels.splice(labels.indexOf(change.drop), 1);
        }
        if (labels.length) {
          folderExcludes[folder.path] = labels;
        }
      }
      this.loading.setExcludes = true;
      this.error.setExcludes = "";
      this.error.newExclude = "";
      const fail = (message) => {
        this.error.setExcludes = message;
        this.loading.setExcludes = false;
      };
      this.runModuleTask({
        action: "set-client-excludes",
        data: {
          name: this.name,
          excludes: excludes || this.machineExcludes,
          folder_excludes: folderExcludes,
        },
        completed: () => {
          this.loading.setExcludes = false;
          if (fromField) {
            this.newExclude = "";
          }
          this.listFolders();
        },
        validationFailed: (errors) => {
          this.loading.setExcludes = false;
          const key = "machine." + errors[0].error;
          const message = this.$te(key)
            ? this.$t(key)
            : this.$t("error.generic_error");
          if (fromField) {
            this.error.newExclude = message;
            this.focusElement("newExclude");
          } else {
            this.error.setExcludes = message;
          }
        },
        aborted: fail,
        failed: fail,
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

.mg-bottom-sm {
  margin-bottom: $spacing-03;
}

.breadcrumb {
  margin-bottom: $spacing-03;
}

.page-description {
  margin-top: $spacing-03;
  color: $text-02;
}

.mono {
  font-family: monospace;
}

.mono-input ::v-deep input {
  font-family: monospace;
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  align-items: center;
  gap: $spacing-03;
  margin-bottom: $spacing-05;
}

.tiles {
  margin-bottom: $spacing-05;
}

.summary-tile {
  height: 100%;
  min-height: 6rem;
}

.summary-label {
  margin-bottom: $spacing-03;
  font-size: 0.75rem;
  color: $text-02;
}

.summary-value {
  font-size: 1.25rem;
}

.tile-title {
  margin-bottom: $spacing-05;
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

.errors-button {
  padding: 0;
  border: 0;
  background: none;
  cursor: pointer;
}

.add-folder,
.add-exclude {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: $spacing-03 $spacing-05;
  margin-top: $spacing-05;
  margin-bottom: $spacing-05;
}

.add-folder-input,
.add-exclude-input {
  flex: 1 1 18rem;
}

// Line the button up with the input, below the label
.add-folder-button,
.add-exclude-button {
  margin-top: 1.5rem;
}

.no-excludes {
  color: $text-02;
}

.builtin-toggle {
  display: flex;
  align-items: center;
  gap: $spacing-03;
  margin-top: $spacing-05;
  padding: 0;
  border: 0;
  background: none;
  color: $link-01;
  cursor: pointer;
  font-size: 0.875rem;
}

.builtin-block {
  margin-top: $spacing-05;
  margin-bottom: $spacing-05;
}

.builtin-list {
  display: flex;
  flex-wrap: wrap;
  gap: $spacing-02;
}

.builtin-list ::v-deep .bx--tag {
  margin: 0;
}
</style>
