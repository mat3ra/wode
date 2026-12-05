import JSONSchemasInterface from "@mat3ra/esse/dist/js/esse/JSONSchemasInterface";
import esseSchemas from "@mat3ra/esse/dist/js/schemas.json";
import { Material } from "@mat3ra/made";
import { MetaPropertyHolder } from "@mat3ra/prode";
import { ApplicationRegistry } from "@mat3ra/standata";
import StandataDriver from "@mat3ra/standata/dist/js/StandataDriver";
import { expect } from "chai";
import type { JSONSchema7 } from "json-schema";

import { Subworkflow } from "../../src/js";

const espressoUltrasoftSiliconPseudopotential = {
    element: "Si",
    hash: "9d3353ad597f4669d598900a4a25d674",
    filename: "si_pbe_gbrv_1.0.upf",
    path: "/export/share/pseudo/si/gga/pbe/gbrv/1.0/us/si_pbe_gbrv_1.0.upf",
    apps: ["espresso", "q3"],
    exchangeCorrelation: { functional: "pbe", approximation: "gga" },
    name: "pseudopotential",
    source: "gbrv",
    type: "us",
    version: "1.0",
};

function createVaspSiliconPseudopotential(variant: string, version: string) {
    return {
        element: "Si",
        hash: `${version}-${variant}`,
        filename: "POTCAR",
        path: `/export/share/pseudo/si/gga/pbe/vasp/${version}/paw/${variant}/POTCAR`,
        apps: ["vasp"],
        exchangeCorrelation: { functional: "pbe", approximation: "gga" },
        name: "pseudopotential",
        source: "vasp",
        type: "paw",
        version,
    };
}

function createMetaPropertyHolder(data: object) {
    return new MetaPropertyHolder({
        slug: "pseudopotential",
        data,
    } as unknown as ConstructorParameters<typeof MetaPropertyHolder>[0]);
}

function createSubworkflow(applicationName: string, methodSubtype = "us", build = "") {
    return new Subworkflow({
        _id: `${applicationName}-total-energy`,
        name: "Total Energy",
        application: {
            ...new ApplicationRegistry().findApplication({ name: applicationName }),
            ...(build ? { build } : {}),
        },
        properties: [],
        model: {
            type: "dft",
            subtype: "gga",
            functional: "pbe",
            method: { type: "pseudopotential", subtype: methodSubtype, data: {} },
        },
        units: [],
        schemaVersion: "2022.8.16",
        isDraft: false,
    } as unknown as ConstructorParameters<typeof Subworkflow>[0]);
}

function getSelectedPseudopotentialPaths(subworkflow: Subworkflow) {
    const { pseudo } = subworkflow.model.method.data as {
        pseudo?: { path: string }[];
    };
    return (pseudo || []).map((item) => item.path);
}

describe("Subworkflow.updateMethodData", () => {
    before(() => {
        JSONSchemasInterface.setSchemas(esseSchemas as JSONSchema7[]);
        ApplicationRegistry.setDriver(new StandataDriver());
    });

    const material = Material.createDefault();
    const metaProperties = [createMetaPropertyHolder(espressoUltrasoftSiliconPseudopotential)];

    it("selects a pseudopotential for the application it is shipped for", () => {
        const subworkflow = createSubworkflow("espresso");

        subworkflow.updateMethodData([material], metaProperties);

        expect(getSelectedPseudopotentialPaths(subworkflow)).to.deep.equal([
            espressoUltrasoftSiliconPseudopotential.path,
        ]);
    });

    it("selects a pseudopotential whose apps include q3", () => {
        const subworkflow = createSubworkflow("q3");

        subworkflow.updateMethodData([material], metaProperties);

        expect(getSelectedPseudopotentialPaths(subworkflow)).to.deep.equal([
            espressoUltrasoftSiliconPseudopotential.path,
        ]);
    });

    it("selects nothing when apps does not include the application", () => {
        const subworkflow = createSubworkflow("vasp");

        subworkflow.updateMethodData([material], metaProperties);

        expect(getSelectedPseudopotentialPaths(subworkflow)).to.deep.equal([]);
    });

    describe("VASP", () => {
        const olderDefault = createVaspSiliconPseudopotential("default", "5.2");
        const fractional = createVaspSiliconPseudopotential(".25", "5.4");
        const matchingDefault = createVaspSiliconPseudopotential("default", "5.4");
        const vaspMetaProperties = [olderDefault, fractional, matchingDefault].map(
            createMetaPropertyHolder,
        );

        it("selects the default POTCAR of the version VASP is tied to", () => {
            const subworkflow = createSubworkflow("vasp", "paw");

            subworkflow.updateMethodData([material], vaspMetaProperties);

            expect(getSelectedPseudopotentialPaths(subworkflow)).to.deep.equal([
                matchingDefault.path,
            ]);
        });

        it("selects the same POTCAR for another build of that version", () => {
            const subworkflow = createSubworkflow("vasp", "paw", "Intel");

            subworkflow.updateMethodData([material], vaspMetaProperties);

            expect(getSelectedPseudopotentialPaths(subworkflow)).to.deep.equal([
                matchingDefault.path,
            ]);
        });
    });
});
