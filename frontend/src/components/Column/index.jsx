import React, { useContext } from "react";
import Endoscope from "../Endoscope";
import { DashboardContext } from "../../context/DashboardContext";

const Column = ({ endoscopes }) => {
  //console.log(endoscopes);
  const { column_titles } = useContext(DashboardContext);
  return (
    <div className="divide-y text-white mx-8 w-1/2">
      <table className="table-auto w-full">
        <thead>
          <tr className="h-8 w-full border-b-2 border-gray-700
                         text-base text-left text-sanaGray-600 font-semibold">
            {column_titles.map((title, i) => (
              <th key={title}>
                {title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
      {endoscopes.map((endo, idx, arr) => {
        return (
          endo.heading ? (
            <tr key={idx} className="text-sanaGray-400 bg-sanaGray-900 h-12">
              <td colSpan="4">
                <h3 className="text-lg pt-0 pl-3 font-semibold">
                  {endo.heading}
                </h3>
              </td>
            </tr>
          ) : endo.name ? (
              <Endoscope key={idx} endoscope={endo} />
          ) : null
        );
      })}
        </tbody>
      </table>
    </div>
  );
};

export default Column;
