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
        <ClientOwnerModal ref="owner" @saved="listClient" />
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
            <cv-overflow-menu-item
              @click="$refs.owner.show(name, client && client.owner_email)"
            >
              <NsMenuItem :icon="Edit20" :label="$t('machine.edit_owner')" />
            </cv-overflow-menu-item>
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
          <!-- Text, not a tooltip: a tooltip does not open on a touch screen -->
          <NsInlineNotification
            v-if="folders.some((f) => f.clock_ahead)"
            kind="warning"
            :title="$t('clients.folder_clock_ahead_title')"
            :description="$t('clients.folder_clock_ahead_description')"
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
                      v-if="folderTag(row) === 'disabled'"
                      kind="gray"
                      :label="$t('clients.folder_disabled')"
                    />
                    <NsTag
                      v-else-if="folderTag(row) === 'late_admin'"
                      kind="red"
                      :label="$t('clients.state_late_admin')"
                      :icon="stateIcon('late_admin')"
                    />
                    <NsTag
                      v-else-if="folderTag(row) === 'late'"
                      kind="gray"
                      class="tag-late"
                      :label="$t('clients.state_late')"
                      :icon="stateIcon('late')"
                    />
                    <NsTag
                      v-else-if="folderTag(row) === 'never'"
                      kind="gray"
                      :label="$t('clients.folder_never')"
                      :icon="Help16"
                    />
                    <NsTag
                      v-else-if="folderTag(row) === 'ok'"
                      kind="green"
                      :label="$t('clients.state_ok')"
                      :icon="CheckmarkFilled16"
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
                      @click="errorsPath = row.path"
                    >
                      <!-- Gray: a disabled folder does not count for the machine state nor the mails,
                           and excluded errors go away with the next backup -->
                      <NsTag
                        :kind="
                          row.disabled || row.errors_excluded ? 'gray' : 'red'
                        "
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
                    <NsTag
                      v-if="row.clock_ahead"
                      kind="gray"
                      :class="{ 'tag-late': !row.disabled }"
                      :label="$t('clients.folder_clock_ahead')"
                      :icon="WarningFilled16"
                    />
                  </template>
                </cv-data-table-cell>
                <cv-data-table-cell>
                  <NsButton
                    kind="ghost"
                    size="small"
                    @click="excludesPath = row.path"
                    >{{
                      row.exclusions
                        ? $tc("machine.exclusions_count", row.exclusions, {
                            count: row.exclusions,
                          })
                        : $t("machine.exclusions_none")
                    }}</NsButton
                  >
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
                    <cv-overflow-menu-item @click="excludesPath = row.path">
                      <NsMenuItem
                        :icon="Filter20"
                        :label="$t('machine.exclusions_menu')"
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
                      @click="errorsPath = row.path"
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
          <i18n path="machine.builtin_note" tag="p" class="builtin-note">
            <template #count>{{ defaultExcludes.length }}</template>
            <template #policies>
              <cv-link href="#" @click.prevent="goToPolicies">{{
                $t("machine.policies_link")
              }}</cv-link>
            </template>
          </i18n>
        </cv-tile>
      </cv-column>
    </cv-row>
    <FolderExcludesModal
      :machine="name"
      :folder="excludesFolder"
      :refreshing="loading.listFolders"
      @close="excludesPath = ''"
      @changed="listFolders"
    />
    <!-- folder errors -->
    <NsModal size="large" :visible="!!folderErrors" @modal-hidden="closeErrors">
      <template slot="title">{{
        $t("clients.folder_errors_title", {
          path: folderErrors ? folderErrors.path : "",
        })
      }}</template>
      <template slot="content">
        <div v-if="folderErrors">
          <!-- Carbon focuses the Close button otherwise, and a long list scrolls the top out of sight -->
          <p
            class="mg-bottom-sm errors-intro"
            tabindex="-1"
            data-modal-primary-focus
          >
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
          <!-- The errors come from the last backup: an exclusion only clears them at the next one -->
          <NsInlineNotification
            v-if="errorRows.some((e) => e.excluded)"
            kind="info"
            :title="$t('clients.folder_errors_excluded_title')"
            :description="$t('clients.folder_errors_excluded_hint')"
            :showCloseButton="false"
          />
          <NsInlineNotification
            v-if="error.excludeError"
            kind="error"
            :title="$t('action.set-client-excludes')"
            :description="error.excludeError"
            :showCloseButton="false"
          />
          <!-- A name such as the LOCK file of a running program comes back at the next backup under other paths -->
          <!-- Without names to skip, Exclude all stands alone above the search -->
          <div
            v-if="nameSuggestions.length || pathsToExclude.length > 1"
            :class="{ 'name-suggestions': nameSuggestions.length }"
          >
            <p v-if="nameSuggestions.length" class="name-suggestions-title">
              {{ $t("clients.folder_errors_names_title") }}
            </p>
            <p v-if="nameSuggestions.length" class="name-suggestions-hint">
              {{ $t("clients.folder_errors_names_hint") }}
            </p>
            <template v-for="suggestion in nameSuggestions">
              <div :key="suggestion.name" class="name-suggestion">
                <span class="mono name-suggestion-name">{{
                  suggestion.name
                }}</span>
                <span class="name-suggestion-count">
                  <cv-link
                    href="#"
                    :aria-expanded="
                      openName === suggestion.name ? 'true' : 'false'
                    "
                    @click.prevent="
                      openName =
                        openName === suggestion.name ? '' : suggestion.name
                    "
                    >{{
                      $tc(
                        "clients.folder_errors_name_count",
                        suggestion.count,
                        {
                          count: suggestion.count,
                        }
                      )
                    }}</cv-link
                  >
                </span>
                <template v-if="confirming === 'name:' + suggestion.name">
                  <NsButton
                    kind="ghost"
                    class="block-cancel"
                    size="small"
                    :disabled="excludeBusy"
                    @click="confirming = ''"
                    >{{ core.$t("common.cancel") }}</NsButton
                  >
                  <NsButton
                    kind="primary"
                    class="block-button"
                    size="small"
                    :disabled="excludeBusy"
                    :loading="excluding === 'name:' + suggestion.name"
                    @click="excludeName(suggestion.name)"
                    >{{
                      $t("clients.folder_errors_skip_name_confirm", {
                        name: suggestion.name,
                      })
                    }}</NsButton
                  >
                </template>
                <NsButton
                  v-else
                  kind="tertiary"
                  class="block-button"
                  size="small"
                  :disabled="excludeBusy"
                  @click="confirming = 'name:' + suggestion.name"
                  >{{ $t("clients.folder_errors_skip_name") }}</NsButton
                >
              </div>
              <GroupedPaths
                v-if="openName === suggestion.name"
                :key="suggestion.name + '-paths'"
                :paths="suggestion.paths"
                :folder="folderErrors.path"
                class="name-suggestion-paths"
              />
            </template>
            <div v-if="pathsToExclude.length > 1" class="exclude-all">
              <template v-if="confirming === 'all'">
                <span class="exclude-all-question">{{
                  excludeAllQuestion
                }}</span>
                <NsButton
                  kind="ghost"
                  class="block-cancel"
                  size="small"
                  :disabled="excludeBusy"
                  @click="confirming = ''"
                  >{{ core.$t("common.cancel") }}</NsButton
                >
                <NsButton
                  kind="primary"
                  class="block-button"
                  size="small"
                  :disabled="excludeBusy"
                  :loading="excluding === 'all'"
                  @click="excludeAllErrors"
                  >{{
                    $t("clients.folder_errors_exclude_all", {
                      count: pathsToExclude.length,
                    })
                  }}</NsButton
                >
              </template>
              <NsButton
                v-else
                kind="tertiary"
                class="block-button"
                size="small"
                :disabled="excludeBusy"
                @click="confirming = 'all'"
                >{{
                  $t("clients.folder_errors_exclude_all", {
                    count: pathsToExclude.length,
                  })
                }}</NsButton
              >
            </div>
          </div>
          <!-- The built-in search of NsDataTable never filtered in this window: the page filters, as in Machines -->
          <div class="errors-toolbar">
            <cv-search
              v-model="errorSearch"
              :label="$t('clients.search_errors')"
              :placeholder="$t('clients.search_errors')"
              :clear-aria-label="core.$t('common.clear_search')"
              class="errors-search"
            />
          </div>
          <NsDataTable
            :allRows="filteredErrorRows"
            :columns="[
              $t('clients.col_error_path'),
              $t('clients.col_error_reason'),
              '',
            ]"
            :rawColumns="['path', 'error', 'status']"
            :sortable="true"
            :isLoading="false"
            v-bind="tableLabels"
            @updatePage="errorsPage = $event"
          >
            <template slot="empty-state">
              <NsEmptyState :title="core.$t('common.no_search_results')">
                <template #description>
                  <div>
                    {{ core.$t("common.no_search_results_description") }}
                  </div>
                </template>
              </NsEmptyState>
            </template>
            <template slot="data">
              <cv-data-table-row
                v-for="(row, rowIndex) in errorsPage"
                :key="`${rowIndex}`"
                :value="`${rowIndex}`"
                :class="{ 'excluded-row': row.excluded }"
              >
                <cv-data-table-cell class="break-word mono">{{
                  row.path || "/"
                }}</cv-data-table-cell>
                <cv-data-table-cell class="break-word">{{
                  row.error
                }}</cv-data-table-cell>
                <cv-data-table-cell class="exclude-cell">
                  <NsTag v-if="row.excluded" kind="blue" :label="row.status" />
                  <!-- An empty path is the folder itself: removing the folder is the way out -->
                  <NsButton
                    v-else-if="row.excludable"
                    kind="ghost"
                    size="small"
                    :disabled="excludeBusy"
                    :loading="excluding === 'path:' + row.path"
                    @click="excludeErrorPath(row.path)"
                    >{{ $t("clients.folder_error_exclude") }}</NsButton
                  >
                </cv-data-table-cell>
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
import ClientOwnerModal from "@/components/ClientOwnerModal";
import FolderExcludesModal from "@/components/FolderExcludesModal";
import GroupedPaths from "@/components/GroupedPaths";
import {
  excludablePath,
  pathExcluded,
  pathParts,
  pathRule,
  plainName,
} from "@/lib/excludes";
import Play20 from "@carbon/icons-vue/es/play/20";
import Pause20 from "@carbon/icons-vue/es/pause/20";
import WarningAlt20 from "@carbon/icons-vue/es/warning--alt/20";
import CheckmarkFilled16 from "@carbon/icons-vue/es/checkmark--filled/16";
import ErrorFilled16 from "@carbon/icons-vue/es/error--filled/16";
import WarningFilled16 from "@carbon/icons-vue/es/warning--filled/16";
import Help16 from "@carbon/icons-vue/es/help/16";

// Kopia compares paths as text: a Windows path keeps its backslashes and drive letter
const FOLDER_PATTERNS = [/^\/./, /^[A-Za-z]:\\/, /^\\\\[^\\]+\\[^\\]+/];

// Same limit as set-client-excludes
const MAX_EXCLUDES = 500;

// Text that sorts worst first. The table sorts by the plain value of the column.
function folderSortKey(folder) {
  if (folder.state === "late_admin") return "1";
  if (folder.state === "late") return "2";
  if (folder.state === "ok") {
    if (folder.error_count > 0) return "3";
    return folder.last_backup ? "5" : "4";
  }
  if (folder.state === "disabled") return "6";
  return "7";
}

export default {
  name: "Machine",
  components: {
    ClientEnrollmentModal,
    ClientResetModal,
    ClientRemoveModal,
    ClientOwnerModal,
    FolderExcludesModal,
    GroupedPaths,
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
      foldersRequest: 0,
      clientRequest: 0,
      // Not in the icon service of ns8-ui-lib
      Play20,
      Pause20,
      WarningAlt20,
      CheckmarkFilled16,
      WarningFilled16,
      Help16,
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
      excludesPath: "",
      defaultExcludes: [],
      foldersPage: [],
      errorsPage: [],
      folderColumns: ["path", "last_backup", "size", "state", "exclusions"],
      errorsPath: "",
      // Set from the Clients page: open the errors once the folders are known
      openErrors: false,
      // Set from the Clients page: put the cursor in the add folder field
      openAdd: false,
      // The button that keeps its spinner until the folders are read again
      excluding: "",
      // The exclusion waiting for a second click, with the same keys as excluding
      confirming: "",
      // The name to skip whose files are shown
      openName: "",
      errorSearch: "",
      folderToRemove: "",
      busyFolder: "",
      newFolder: "",
      loading: {
        listClients: false,
        listFolders: false,
        addFolder: false,
        removeFolder: false,
      },
      error: {
        listClients: "",
        listFolders: "",
        folderAction: null,
        removeFolder: "",
        newFolder: "",
        excludeError: "",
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
    folderRows() {
      return this.folders.map((folder) => ({
        ...folder,
        // The tags read folder_state. state is only the sort key, worst first.
        folder_state: folder.state,
        state: folderSortKey(folder),
        exclusions: folder.excludes.length,
      }));
    },
    excludesFolder() {
      return this.folders.find((f) => f.path === this.excludesPath) || null;
    },
    // Read from the list so a new exclusion shows at once after the refresh
    folderErrors() {
      return this.folders.find((f) => f.path === this.errorsPath) || null;
    },
    // Only the errors shown: a partial list leaves the others for the next backup
    filteredErrorRows() {
      const search = this.errorSearch.trim().toLowerCase();
      if (!search) {
        return this.errorRows;
      }
      return this.errorRows.filter(
        (e) =>
          e.path.toLowerCase().includes(search) ||
          e.error.toLowerCase().includes(search)
      );
    },
    // The rows found by the search: a search such as GrShaderCache then excludes just those
    // The server refuses the whole list for one rule twice: compare the rules, not the path texts
    // What fits under the limit of the server, with the rules already saved
    pathsToExclude() {
      const room = this.folderErrors
        ? MAX_EXCLUDES - this.folderErrors.excludes.length
        : 0;
      return this.pathsToTry.slice(0, Math.max(room, 0));
    },
    excludeAllQuestion() {
      const count = this.pathsToExclude.length;
      const total = this.pathsToTry.length;
      return count < total
        ? this.$t("clients.folder_errors_exclude_some_question", {
            count,
            total,
            max: MAX_EXCLUDES,
          })
        : this.$t("clients.folder_errors_exclude_all_question", { count });
    },
    pathsToTry() {
      if (!this.folderErrors) {
        return [];
      }
      const rules = new Set(this.folderErrors.excludes.map((e) => e.rule));
      const paths = [];
      for (const row of this.filteredErrorRows) {
        const rule = row.excludable && !row.excluded && pathRule(row.path);
        if (rule && !rules.has(rule)) {
          rules.add(rule);
          paths.push(row.path);
        }
      }
      return paths;
    },
    excludeBusy() {
      return !!this.excluding || this.loading.listFolders;
    },
    // Names that fail more than once, most frequent first
    nameSuggestions() {
      const paths = {};
      for (const row of this.errorRows) {
        const name = pathParts(row.path).pop();
        if (!row.excluded && row.excludable && plainName(name)) {
          (paths[name] = paths[name] || []).push(row.path);
        }
      }
      return Object.entries(paths)
        .filter(([, list]) => list.length > 1)
        .sort((a, b) => b[1].length - a[1].length)
        .slice(0, 3)
        .map(([name, list]) => ({ name, count: list.length, paths: list }));
    },
    errorRows() {
      if (!this.folderErrors) {
        return [];
      }
      const excludes = this.folderErrors.excludes;
      const rules = excludes
        .filter((e) => e.type === "path")
        .map((e) => e.rule);
      const names = excludes
        .filter((e) => e.type === "pattern" && plainName(e.rule))
        .map((e) => e.rule);
      return this.folderErrors.errors.map((e) => {
        const excluded = pathExcluded(e.path, rules, names);
        return {
          ...e,
          excluded,
          excludable: excludablePath(e.path),
          status: excluded ? this.$t("clients.folder_error_excluded") : "",
        };
      });
    },
  },
  watch: {
    "q.machine"(machine) {
      if (machine && machine !== this.name) {
        this.loadMachine(machine);
      }
    },
  },
  created() {
    const params = this.getQueryParamsForApp();
    this.name = params.machine || "";
    this.openErrors = params.errors === "1";
    this.openAdd = params.add === "1";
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
      this.excludesPath = "";
      this.errorsPath = "";
      this.openErrors = this.getQueryParamsForApp().errors === "1";
      this.openAdd = this.getQueryParamsForApp().add === "1";
      this.errorSearch = "";
      this.excluding = "";
      this.confirming = "";
      this.error.excludeError = "";
      this.folderToRemove = "";
      this.busyFolder = "";
      this.newFolder = "";
      this.error.newFolder = "";
      this.error.folderAction = null;
      this.listClient();
      this.listFolders();
    },
    stateIcon(state) {
      if (state === "ok") return CheckmarkFilled16;
      if (state === "late_admin") return ErrorFilled16;
      if (state === "late") return WarningFilled16;
      // Gray and no icon: the default one would read as unknown
      if (state === "disabled") return null;
      return Help16;
    },
    // Which state tag a folder shows, "" for none. The page never guesses: it reads the server state.
    folderTag(row) {
      if (row.folder_state === "disabled") return "disabled";
      if (row.folder_state === "late_admin") return "late_admin";
      if (row.folder_state === "late") return "late";
      if (row.folder_state === "ok") {
        if (!row.last_backup) return "never";
        // The errors tag speaks for this folder
        return row.error_count > 0 ? "" : "ok";
      }
      return "";
    },
    closeErrors() {
      this.errorSearch = "";
      this.confirming = "";
      this.openName = "";
      this.errorsPath = "";
      this.error.excludeError = "";
    },
    excludeErrorPath(path) {
      this.excluding = "path:" + path;
      this.addExcludes([{ type: "path", value: path }]);
    },
    excludeName(name) {
      this.excluding = "name:" + name;
      const paths = this.errorRows
        .filter(
          (e) => !e.excluded && e.excludable && pathParts(e.path).pop() === name
        )
        .map((e) => e.path);
      this.addExcludes([
        {
          type: "pattern",
          value: name,
          paths: paths.slice(0, 20),
          error_count: paths.length,
        },
      ]);
    },
    excludeAllErrors() {
      this.excluding = "all";
      this.addExcludes(
        this.pathsToExclude.map((path) => ({ type: "path", value: path }))
      );
    },
    // The server gets the whole list of the folder, the stored rules go back verbatim
    addExcludes(added) {
      const folder = this.folderErrors;
      const excludes = folder.excludes
        .map((e) => ({ type: "raw", value: e.rule }))
        .concat(added);
      const machine = this.name;
      this.error.excludeError = "";
      const done = (message) => {
        // The admin moved to another machine meanwhile: free the buttons, the list is not this one
        if (machine !== this.name) {
          this.excluding = "";
          this.confirming = "";
          return;
        }
        this.error.excludeError = message || "";
        this.listFolders();
      };
      this.runModuleTask({
        action: "set-client-excludes",
        data: { name: this.name, path: folder.path, excludes },
        completed: () => done(""),
        validationFailed: (errors) => {
          const key = "machine." + errors[0].error;
          done(this.$te(key) ? this.$t(key) : this.$t("error.generic_error"));
        },
        aborted: done,
        failed: done,
      });
    },
    goToClients() {
      this.goToAppPage(this.instanceName, "clients");
    },
    goToPolicies() {
      this.goToAppPage(this.instanceName, "policies", {
        section: "exclusions",
      });
    },
    // Put the cursor at the end of the field so the admin types the end of the path
    getConfiguration() {
      const done = () => {};
      this.runModuleTask({
        action: "get-configuration",
        completed: (config) => {
          this.host = config.host;
          this.defaultExcludes = config.default_excludes || [];
        },
        aborted: done,
        failed: done,
      });
    },
    listClient() {
      // Two quick actions start two lists: only the newest may fill the tile
      const request = ++this.clientRequest;
      this.loading.listClients = true;
      this.error.listClients = "";
      this.notFound = false;
      const fail = (message) => {
        if (request !== this.clientRequest) {
          return;
        }
        this.error.listClients = message;
        this.loading.listClients = false;
      };
      this.runModuleTask({
        action: "list-clients",
        completed: (output) => {
          if (request !== this.clientRequest) {
            return;
          }
          this.client = output.clients.find((c) => c.name === this.name);
          this.notFound = !this.client;
          this.loading.listClients = false;
        },
        aborted: fail,
        failed: fail,
      });
    },
    listFolders() {
      // Two quick clicks start two lists: only the newest may fill the table
      const request = ++this.foldersRequest;
      this.loading.listFolders = true;
      this.error.listFolders = "";
      const fail = (message) => {
        if (request !== this.foldersRequest) {
          return;
        }
        this.error.listFolders = message;
        this.loading.listFolders = false;
        this.excluding = "";
        this.confirming = "";
      };
      this.runModuleTask({
        action: "list-client-folders",
        data: { name: this.name },
        completed: (output) => {
          if (request !== this.foldersRequest) {
            return;
          }
          this.folders = output.folders.map((f) => ({
            ...f,
            excludes: f.excludes || [],
          }));
          this.loading.listFolders = false;
          this.excluding = "";
          this.confirming = "";
          // Wait for the folder list: it moves the field down when it shows
          if (this.openAdd) {
            this.openAdd = false;
            this.$nextTick(() => this.focusElement("newFolder"));
          }
          if (this.openErrors) {
            this.openErrors = false;
            // Disabled folders do not count in the errors tag of the clients list
            const failing = this.folders.find(
              (f) => !f.disabled && f.error_count > 0
            );
            this.errorsPath = failing ? failing.path : "";
          }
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
        } else {
          // Show the new state at once, the list below only confirms it
          this.folders = this.folders.map((f) =>
            f.path === folder.path
              ? { ...f, disabled: !enabled, state: enabled ? "" : "disabled" }
              : f
          );
        }
        this.listFolders();
        this.listClient();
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
          this.listClient();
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
          this.listClient();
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

.excluded-row .break-word {
  color: $text-02;
}

// One grid for all rows, so every button takes the width of the widest one, confirm text included
.name-suggestions {
  display: grid;
  grid-template-columns: auto 1fr auto auto;
  align-items: center;
  gap: $spacing-03 $spacing-05;
  background-color: $ui-02;
  border-left: 3px solid $interactive-01;
  padding: $spacing-05;
  margin-bottom: $spacing-05;

  .name-suggestions-title,
  .name-suggestions-hint,
  .name-suggestion-paths {
    grid-column: 1 / -1;
  }

  .name-suggestion,
  .exclude-all {
    display: contents;
  }

  .exclude-all-question {
    grid-column: 1 / 3;
    text-align: right;
  }

  .block-cancel {
    grid-column: 3;
  }

  .block-button {
    grid-column: 4;
    width: 100%;
    max-width: none;
  }
}

.name-suggestions-title {
  font-weight: 600;
}

.name-suggestions-hint {
  color: $text-02;
}

.name-suggestion-name {
  font-weight: 600;
}

.name-suggestion-count {
  color: $text-02;
}

.errors-intro:focus {
  outline: none;
}

.exclude-all-question {
  color: $text-02;
}

.errors-toolbar {
  display: flex;
  align-items: center;
  gap: $spacing-05;
  margin-bottom: $spacing-03;
}

.errors-search {
  flex: 1 1 auto;
  min-width: 11.25rem;
}

.exclude-all {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: $spacing-03;
  margin-bottom: $spacing-03;
}

.block-button {
  min-width: 11.25rem;
}

.exclude-cell {
  white-space: nowrap;
  text-align: right;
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

.add-folder {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: $spacing-03 $spacing-05;
  margin-top: $spacing-05;
  margin-bottom: $spacing-05;
}

.add-folder-input {
  flex: 1 1 18rem;
}

// Line the button up with the input, below the label
.add-folder-button {
  margin-top: 1.5rem;
}

.builtin-note {
  color: $text-02;
  font-size: 0.875rem;
}
</style>
