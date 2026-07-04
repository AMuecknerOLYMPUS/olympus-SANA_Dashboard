import React from "react";
import StatusIndicator from "../StatusIndicator";
import WarningOrange from "../../assets/WarningOrange.svg";

const Endoscope = ({ endoscope }) => {
  const { type, name, location, status, serialno } = endoscope;
  const hasWarning = status.no == 9 || status.wait_for_release_overdue;
  const locationColor = hasWarning ? "text-errorLight" : "text-sanaGray-100";

  return (
    <tr className="border-b-2 border-gray-700 text-lg font-semibold h-12">
      <td className="mt-2  whitespace-nowrap">{type}</td>
      <td className="h-12 whitespace-nowrap">
        <div className="flex flex-col">
          <div className="p-0 m-0 ">{name}</div>
          <div className="mx-0 -my-1 text-xs text-sanaGray-600">{serialno}</div>
        </div>
      </td>
      <td>
        <StatusIndicator status={status} />
      </td>
      <td className="mt-1">
        <div className="flex">
        { hasWarning ? (
            <div className="pr-2 mt-0.5">
              <img width="32" src={WarningOrange} alt="Warn" />
            </div>
          ) : null }
        <div className={`mt-1 whitespace-nowrap ${locationColor}`}>
          {location}
        </div>
        </div>
      </td>
    </tr>
  );

};

export default Endoscope;
