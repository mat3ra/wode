import { PERIODIC_TABLE } from "@exabyte-io/periodic-table.js";
import JSONSchemasInterface from "@mat3ra/esse/dist/js/esse/JSONSchemasInterface";
import type {
    BaseMethod,
    InputContextItemSchema,
    PseudopotentialFile,
    QEPwxContextProviderSchema,
} from "@mat3ra/esse/dist/js/types";
import type { AtomicElementValue } from "@mat3ra/made/dist/js/basis/elements";
import type { JSONSchema7 } from "json-schema";
import path from "path";

import materialContextMixin, {
    type MaterialContextMixin,
    type MaterialExternalContext,
    type OrderedMaterial,
} from "../../../mixins/MaterialContextMixin";
import materialsContextMixin, {
    type MaterialsContextMixin,
    type MaterialsExternalContext,
} from "../../../mixins/MaterialsContextMixin";
import type {
    JobExternalContext,
    UnitContext,
    WorkflowExternalContext,
} from "../../base/ContextProvider";
import JSONSchemaDataProvider, {
    type JinjaExternalContext,
} from "../../base/JSONSchemaDataProvider";

export type MethodDataPseudopotential = {
    element: AtomicElementValue;
    filename?: string;
    path?: string;
} & Partial<Pick<NonNullable<PseudopotentialFile["data"]>, "type" | "cutoffs">>;

// TODO: create a task to define correct type for MethodData
type MethodData = BaseMethod["data"] & {
    pseudo?: MethodDataPseudopotential[];
};

export type MethodDataExternalContext = {
    methodData?: MethodData;
};

/**
 * CELL_PARAMETERS in the standard orientation of the lattice type, where pw.x, which looks
 * for symmetry only about its Cartesian axes, finds the lattice's full point group. A
 * template opts in by using it instead of CELL_PARAMETERS; fractional coordinates are the
 * same for both.
 */
type Data = QEPwxContextProviderSchema & {
    CELL_PARAMETERS_STANDARD_REPRESENTATION: QEPwxContextProviderSchema["CELL_PARAMETERS"];
};
type Schema = InputContextItemSchema & { data: Data };
type ExternalContext = JinjaExternalContext &
    WorkflowExternalContext &
    MaterialExternalContext &
    JobExternalContext &
    MethodDataExternalContext &
    MaterialsExternalContext;

interface QEPWXInputDataManager extends MaterialContextMixin, MaterialsContextMixin {}

const jsonSchemaId = "context-providers-directory/by-application/qe-pwx-context-provider";

class QEPWXInputDataManager extends JSONSchemaDataProvider<Schema, ExternalContext> {
    readonly name = "input" as const;

    readonly domain = "executable" as const;

    readonly entityName = "unit" as const;

    isEdited = false;

    methodData?: MethodData;

    jobHasParent: boolean;

    workflowHasRelaxation: boolean;

    static createFromUnitContext(unitContext: UnitContext, externalContext: ExternalContext) {
        const contextItem = this.findContextItem<Schema>(unitContext, "input");

        return new this(contextItem, externalContext);
    }

    readonly jsonSchema: JSONSchema7;

    constructor(config: Partial<Schema>, externalContext: ExternalContext) {
        super(config, externalContext);
        this.initMaterialsContextMixin(externalContext);
        this.initMaterialContextMixin(externalContext);

        this.methodData = externalContext.methodData || {};
        this.jobHasParent = externalContext.jobHasParent;
        this.workflowHasRelaxation = externalContext.workflowHasRelaxation;

        const jsonSchema = JSONSchemasInterface.getSchemaById(jsonSchemaId);

        if (!jsonSchema) {
            throw new Error("Failed to get JSON schema");
        }

        this.jsonSchema = jsonSchema;
    }

    /**
     * The reference to the pseudopotential file written into the input: pw.x resolves it inside
     * `pseudo_dir`, so only the file name is used. Applications reading the files from elsewhere
     * override this.
     */
    protected getPseudopotentialReference(element: AtomicElementValue) {
        const pseudo = (this.methodData?.pseudo || []).find((p) => p.element === element);
        return pseudo?.filename || path.basename(pseudo?.path || "");
    }

    protected buildQEPWXContext(material: OrderedMaterial): Data {
        const basis = material.getBasis();
        const lattice = material.getLattice();
        const { jobHasParent, workflowHasRelaxation } = this;

        const ATOMIC_SPECIES = basis.uniqueElements.map((symbol) => {
            return {
                X: symbol,
                Mass_X: PERIODIC_TABLE[symbol].atomic_mass,
                PseudoPot_X: this.getPseudopotentialReference(symbol),
            };
        });

        const uniqueElementsWithLabels = [...new Set(basis.elementsWithLabelsArray)];

        const ATOMIC_SPECIES_WITH_LABELS = uniqueElementsWithLabels.map((symbol) => {
            if (symbol.length > 3) {
                throw new Error(`Species ${symbol} is longer than the 3 characters pw.x reads`);
            }
            const symbolWithoutLabel = symbol.replace(/\d+$/, "") as AtomicElementValue;
            return {
                X: symbol,
                Mass_X: PERIODIC_TABLE[symbolWithoutLabel].atomic_mass,
                PseudoPot_X: this.getPseudopotentialReference(symbolWithoutLabel),
            };
        });

        const CELL_PARAMETERS = {
            v1: lattice.vectorArrays[0],
            v2: lattice.vectorArrays[1],
            v3: lattice.vectorArrays[2],
        };
        const [v1, v2, v3] = lattice.vectorArraysInStandardOrientation;
        const CELL_PARAMETERS_STANDARD_REPRESENTATION = { v1, v2, v3 };

        const ATOMIC_POSITIONS = basis.elementsCoordinatesConstraintsArray.map(
            ([element, label, coordinate, constraint]) => {
                return {
                    X: `${element}${label ?? ""}`,
                    x: coordinate[0],
                    y: coordinate[1],
                    z: coordinate[2],
                    "if_pos(1)": constraint[0] ? 1 : 0,
                    "if_pos(2)": constraint[1] ? 1 : 0,
                    "if_pos(3)": constraint[2] ? 1 : 0,
                };
            },
        );

        return {
            IBRAV: 0,
            RESTART_MODE: jobHasParent || workflowHasRelaxation ? "restart" : "from_scratch",
            ATOMIC_SPECIES,
            ATOMIC_SPECIES_WITH_LABELS,
            NAT: basis.atomicPositions.length,
            NTYP: basis.uniqueElements.length,
            NTYP_WITH_LABELS: uniqueElementsWithLabels.length,
            ATOMIC_POSITIONS,
            ATOMIC_POSITIONS_WITHOUT_CONSTRAINTS: basis.atomicPositions.join("\n"),
            CELL_PARAMETERS,
            CELL_PARAMETERS_STANDARD_REPRESENTATION,
            contextProviderName: "qe-pwx" as const,
        };
    }

    getDefaultData() {
        // the below values are read from PlanewaveDataManager instead
        // ECUTWFC = 40;
        // ECUTRHO = 200;

        return {
            ...this.buildQEPWXContext(this.material),
            perMaterial: this.materials.map((material) => this.buildQEPWXContext(material)),
        };
    }
}

materialContextMixin(QEPWXInputDataManager.prototype);
materialsContextMixin(QEPWXInputDataManager.prototype);
// methodDataContextMixin(QEPWXInputDataManager.prototype);
// workflowContextMixin(QEPWXInputDataManager.prototype);
// jobContextMixin(QEPWXInputDataManager.prototype);

export default QEPWXInputDataManager;
