#pragma once
#include <cstddef>
#include <cstdint>
#include <vector>

// Validated compute and fragment modules only. Caller guarantees one fixed 64-lane subgroup
// size and GroupNonUniformArithmetic support. Never change the stored library.
static int prg_lower_clusters(std::vector<uint32_t>& w) {
    using U = uint32_t;
    if (w.size() < 5 || w[0] != 0x07230203u || !w[3] || w[3] > 0x3fffffu) return -1;
    size_t entry = 0, functions = 0, types = 0;
    U lane = 0, u = 0, s = 0, boolean = 0, uptr = 0, laneType = 0;
    bool cluster = false, arithmetic = false, basic = false;
    struct Literal { U type, id, value; };
    std::vector<Literal> constants;
    for (size_t i = 5; i < w.size();) {
        U n = w[i] >> 16, op = w[i] & 65535u;
        if (!n || n > w.size()-i) return -1;
        if (op == 17) {
            if (n != 2) return -1;
            cluster |= w[i+1] == 67;
            arithmetic |= w[i+1] == 63;
            basic |= w[i+1] == 61;
        }
        i += n;
    }
    if (!cluster) return 0;
    for (size_t i = 5; i < w.size(); i += w[i] >> 16) {
        const U* p = &w[i];
        U n = *p >> 16, op = *p & 65535u;
        if (!types && op >= 19 && op <= 39) types = i;
        if (!functions && op == 54) functions = i;
        if (op == 15) {
            if (n < 4 || (p[1] != 5 && p[1] != 4) || entry) return -1;
            entry = i;
        } else if (op == 71 && n == 4 && p[2] == 11 && p[3] == 41) {
            if (lane) return -1;
            lane = p[1];
        } else if (op == 72 && n == 5 && p[3] == 11 && p[4] == 41) {
            return -1; // BuiltIn on a struct member
        } else if (op == 20 && n == 2) boolean = p[1];
        else if (op == 21 && n == 4 && p[2] == 32) (p[3] ? s : u) = p[1];
        else if (op == 43 && n == 4) constants.push_back({p[1], p[2], p[3]});
    }
    if (!entry || !types || !functions || types >= functions || !u) return -1;
    U lanePtr = 0;
    for (size_t i = types; i < functions; i += w[i] >> 16) {
        const U* p = &w[i];
        if (*p == ((4u<<16)|32u) && p[2] == 1 && p[3] == u) uptr = p[1];
        if ((*p & 65535u) == 59 && (*p >> 16) >= 4 && p[2] == lane && p[3] == 1)
            lanePtr = p[1];
    }
    if (lane) {
        for (size_t i = types; i < functions; i += w[i] >> 16) {
            const U* p = &w[i];
            if (*p == ((4u<<16)|32u) && p[1] == lanePtr && p[2] == 1) laneType = p[3];
        }
        if (!laneType || (laneType != u && laneType != s)) return -1;
    } else laneType = u;
    const bool addLane = !lane;
    U next = w[3];
    std::vector<U> globals, out(w.begin(), w.begin()+5);
    if (!boolean) {
        boolean = next++;
        globals.insert(globals.end(), {(2u<<16)|20u,boolean});
    }
    if (addLane) {
        if (!uptr) {
            uptr = next++;
            globals.insert(globals.end(), {(4u<<16)|32u,uptr,1,u});
        }
        lane = next++;
        globals.insert(globals.end(), {(4u<<16)|59u,uptr,lane,1});
    }
    auto literal = [&](U type, U value) {
        for (auto c : constants) if (c.type == type && c.value == value) return c.id;
        U id = next++;
        globals.insert(globals.end(), {(4u<<16)|43u,type,id,value});
        return id;
    };
    auto is = [&](U id, U value) {
        for (auto c : constants)
            if (c.id == id && c.value == value && (c.type == u || c.type == s)) return true;
        return false;
    };
    U split = literal(laneType, 32);
    int count = 0;
    size_t globalPos = 0;
    for (size_t i = 5; i < w.size(); i += w[i] >> 16) {
        const U* p = &w[i];
        U n = *p >> 16, op = *p & 65535u;
        if (i == types && addLane) {
            out.insert(out.end(), {(4u<<16)|71u,lane,11,41});
            if (w[entry+1] == 4) out.insert(out.end(), {(3u<<16)|71u,lane,14}); // Flat
        }
        if (i == functions) globalPos = out.size();
        if (op == 17 && p[1] == 67) {
            if (!basic) out.insert(out.end(), {(2u<<16)|17u,61});
            if (!arithmetic) out.insert(out.end(), {(2u<<16)|17u,63});
            continue;
        }
        if (i == entry) {
            U end = 3;
            while (end < n && p[end] >= 0x01000000u) ++end;
            if (end == n) return -1;
            bool listed = false;
            for (U j = end+1; j < n; ++j) listed |= p[j] == lane;
            if (!listed) {
                if (n == 65535u) return -1;
                out.push_back(*p + (1u<<16));
                out.insert(out.end(), p+1, p+n);
                out.push_back(lane);
                continue;
            }
        }
        if ((op >= 349 && op <= 364) || op == 342) {
            if (n < 6) return -1;
            if (p[4] == 3) {
                if (n != 7 || i < functions || !is(p[3],3) || !is(p[6],32)) return -1;
                U t = p[1], id = p[2], scope = p[3], val = p[5], neutral;
                if (!t || (t != u && t != s)) return -1;
                switch (op) {
                    case 349: case 357: case 360: case 361: neutral = 0; break;
                    case 354: case 359: neutral = 0xffffffffu; break;
                    case 353: neutral = 0x7fffffffu; break;
                    case 356: neutral = 0x80000000u; break;
                    default: return -1;
                }
                if (next > 0x3fffffu-7u) return -1;
                U ident = literal(t,neutral), idx = next++, low = next++;
                U a = next++, b = next++, lo = next++, hi = next++;
                // Both collectives execute in the original active set. Other-half
                // lanes contribute the identity, including under divergent control.
                out.insert(out.end(), {
                    (4u<<16)|61u,laneType,idx,lane,
                    (5u<<16)|176u,boolean,low,idx,split,
                    (6u<<16)|169u,t,a,low,val,ident,
                    (6u<<16)|169u,t,b,low,ident,val,
                    (6u<<16)|op,t,lo,scope,0,a,
                    (6u<<16)|op,t,hi,scope,0,b,
                    (6u<<16)|169u,t,id,low,lo,hi
                });
                ++count;
                continue;
            }
        }
        out.insert(out.end(),p,p+n);
    }
    if (!globalPos || next > 0x3fffffu) return -1;
    if (!count) {
        out.assign(w.begin(),w.begin()+5);
        for (size_t i = 5; i < w.size(); i += w[i] >> 16)
            if (w[i] != ((2u<<16)|17u) || w[i+1] != 67)
                out.insert(out.end(), w.begin()+i, w.begin()+i+(w[i]>>16));
    } else {
        out.insert(out.begin()+globalPos,globals.begin(),globals.end());
        out[3] = next;
    }
    w.swap(out);
    return count + 1;
}
